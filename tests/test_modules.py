import json
import math
import unittest

from SyncModulesPython import ModulesRegistry, toJSON
from SyncModulesPython.Core.utils import now

from Tester.scenarios import SCENARIOS

from .utils import commandsOf, createModule, inputCommand

ROOT_UUID = ModulesRegistry.registryUUID


class ModulesTest ( unittest.TestCase ):
	"""
	Behaviour of the modules beyond sync and late join, from Modules.test.js.
	"""

	def testChangeDataIsCommandData ( self ):
		for type, steps in SCENARIOS.items( ):
			if type in ( "PointsModule", "BezierCurveModule", "BezierPatchModule" ):
				continue ### legacy, as in JS: the change data is every point, the command data the changed ones
			module, registry, outputs = createModule( type )
			changes = [ ]
			module.setOnChange( module.commands.any, lambda data, change: changes.append( ( change, json.loads( toJSON( data ) ) ) ) )
			for name, run in steps:
				with self.subTest( f"{ type } { name }" ):
					outputs.clear( )
					changes.clear( )
					run( module, registry )
					for payload in outputs:
						### unset data is None in changes, left out of commands
						data = json.loads( toJSON( payload[ "data" ] ) ) or ( { "image": None } if type == "ImageModule" else { } )
						if payload[ "moduleUUID" ] == module.UUID:
							self.assertIn( ( payload[ "command" ], data ), changes )

	def testUnsetDataIsNotSent ( self ):
		for type, field in ( ( "ImageModule", "image" ), ( "MeshModule", "data" ), ( "AudioModule", "data" ) ):
			module, _, _ = createModule( type )
			self.assertNotIn( field, module.getState( ) )

	def testCopies ( self ):
		module, _, _ = createModule( "TransformModule" )
		module.transform[ "translation" ][ 0 ] = 42
		self.assertEqual( module.transform[ "translation" ], [ 0, 0, 0 ] )

		module, _, _ = createModule( "DisplaysModule" )
		module.setGeometries( [ { "label": "d", "corners": [ [ 0, 0, 0 ] ] } ] )
		module.geometries[ 0 ][ "corners" ][ 0 ][ 0 ] = 42
		self.assertEqual( module.geometries, [ { "label": "d", "corners": [ [ 0, 0, 0 ] ] } ] )

	def testTags ( self ):
		module, _, outputs = createModule( "ScalarModule" )
		outputs.clear( )
		changes = [ ]
		module.setOnChange( module.commands.any, lambda data, change: changes.append( ( change, data ) ) )

		module.addTag( "a", True )
		module.addTag( "a", True )
		module.removeTag( "x", True )
		with self.assertLogs( "SyncModules", "WARNING" ):
			module.addTag( 5, True )
		self.assertEqual( commandsOf( outputs ), [ "ADD_TAG" ] )
		self.assertEqual( changes, [ ( "ADD_TAG", { "tag": "a" } ) ] )
		self.assertTrue( module.hasTag( "a" ) )
		self.assertEqual( module.getState( )[ "tags" ], [ "a" ] )

		module.setState( { "tags": [ "b", "c" ] } )
		self.assertEqual( module.tags, [ "b", "c" ] )
		module.setState( { "label": "kept" } )
		self.assertEqual( module.tags, [ "b", "c" ] )
		module.setState( { "tags": "not a list" } )
		self.assertNotIn( "tags", module.getState( ) )

	def testDecode ( self ):
		module, _, _ = createModule( "TextModule" )
		decoded = [ ]
		decode = module.decode
		module.decode = lambda payload: decoded.append( payload ) or decode( payload )
		inputCommand( module, "UPDATE_TEXT", { "text": "t" } )
		self.assertEqual( len( decoded ), 1 )
		self.assertEqual( module.text, "t" )

	def testOffAxisMatrices ( self ):
		DisplaysModule = createModule( "DisplaysModule" )[ 0 ].__class__
		corners = [ [ -1, -1, 0 ], [ 1, -1, 0 ], [ -1, 1, 0 ], [ 1, 1, 0 ] ]
		matrices = DisplaysModule.offAxisMatrices( corners, [ 0, 0, 1 ], 1, 10 )
		self.assertEqual( matrices[ "projection" ][ 0 ], 1 )
		self.assertEqual( matrices[ "view" ][ 14 ], -1 )
		self.assertIsNone( DisplaysModule.offAxisMatrices( corners, [ 0, 0, -1 ], 1, 10 ) )
		self.assertIsNone( DisplaysModule.offAxisMatrices( [ [ 0, 0, 0 ] ] * 4, [ 0, 0, 1 ], 1, 10 ) )

	def testTextLog ( self ):
		module, _, _ = createModule( "TextLogModule" )
		module.addText( "a" )
		module.addText( "b" )
		a, b = module.textLogs
		module.updateText( { "UUID": a[ "UUID" ], "text": "c" } )
		self.assertEqual( module.textLogs, [ { **a, "text": "c" }, b ] )

		module.setState( { "textLogs": [ None, b ] } )
		self.assertEqual( module.textLogs, [ b ] )

	def testPrimitive ( self ):
		module, _, outputs = createModule( "OPrimitiveModule" )
		outputs.clear( )
		for primitive in ( "Banana", module.primitiveTypes.__module__ ):
			with self.assertLogs( "SyncModules", "WARNING" ):
				module.setPrimitive( primitive, True )
		self.assertEqual( module.primitive, "Sphere" )
		self.assertEqual( outputs, [ ] )

	def testPing ( self ):
		module, _, outputs = createModule( "PingModule" )
		inputCommand( module, module.commands.ping, { "pingTime": 1000, "pinger": "other" } )
		self.assertEqual( commandsOf( outputs ), [ "PONG" ] )
		self.assertEqual( outputs[ 0 ][ "data" ][ "ponger" ], module.localUUID )

		module.ping( True )
		ping = outputs[ -1 ][ "data" ]
		inputCommand( module, module.commands.pong, { **ping, "pongTime": 0, "ponger": "A" } )
		inputCommand( module, module.commands.pong, { **ping, "pinger": "other", "pongTime": 0, "ponger": "B" } )
		self.assertEqual( [ *module.pongs ], [ "A" ] )


class ObjectTest ( unittest.TestCase ):
	"""
	Scene graph.
	"""

	def setUp ( self ):
		self.outputs = [ ]
		self.registry = ModulesRegistry( self.outputs.append )
		self.a, self.b, self.c = [ self.registry.addModule( "ObjectModule" ) for _ in range( 3 ) ]

	def testMove ( self ):
		parents = [ ]
		self.c.setOnChange( self.c.changes.setParent, lambda data, change: parents.append( data[ "parent" ] ) )
		self.a.addChildren( [ self.c.UUID ] )
		self.a.addChildren( [ self.c.UUID ] )
		self.b.addChildren( [ self.c.UUID ], True )
		self.assertEqual( ( self.a.children, self.b.children ), ( [ ], [ self.c.UUID ] ) )
		self.b.removeChildren( [ self.c.UUID ] )
		self.assertEqual( parents, [ self.a.UUID, self.b.UUID, ROOT_UUID ] )
		self.assertEqual( commandsOf( self.outputs ), [ "ADD_CHILDREN" ] )

	def testIgnoredChildren ( self ):
		scalar = self.registry.addModule( "ScalarModule" )
		self.a.addChildren( [ self.b.UUID ] )
		self.b.addChildren( [ self.c.UUID ] )
		self.c.addChildren( [ self.a.UUID, self.c.UUID, scalar.UUID, "unknown" ] )
		self.assertEqual( self.c.children, [ ] )
		self.assertEqual( self.a.parent, ROOT_UUID )

	def testRemove ( self ):
		self.a.addChildren( [ self.b.UUID ] )
		self.b.addChildren( [ self.c.UUID ] )
		self.registry.removeModule( self.b.UUID, True )
		self.assertEqual( commandsOf( self.outputs ), [ "REMOVE_CHILDREN", "REMOVE_CHILDREN", "REMOVE_MODULE" ] )
		self.assertEqual( ( self.a.children, self.c.parent ), ( [ ], ROOT_UUID ) )

	def testReceivedRemovalSendsNothing ( self ):
		self.a.addChildren( [ self.b.UUID ] )
		inputCommand( self.registry, self.registry.commands.removeModule, { "UUID": self.a.UUID } )
		self.assertEqual( self.outputs, [ ] )

	def testWithoutRegistry ( self ):
		self.a.setRegistry( None )
		self.a.addChildren( [ self.b.UUID ] )
		self.a.delete( )


class AvatarTest ( unittest.TestCase ):
	"""
	Parts and poses.
	"""

	def setUp ( self ):
		self.outputs = [ ]
		self.registry = ModulesRegistry( self.outputs.append )
		self.avatar = self.registry.addModule( "AvatarModule" )
		self.parts = { role: self.registry.addModule( "ObjectModule" ) for role in self.avatar.parts }
		self.avatar.setParts( { role: part.UUID for role, part in self.parts.items( ) } )

	def testParts ( self ):
		self.assertEqual( self.avatar.children, [ part.UUID for part in self.parts.values( ) ] )
		self.assertIs( self.avatar.getPart( "left" ), self.parts[ "left" ] )
		with self.assertLogs( "SyncModules", "WARNING" ):
			self.avatar.setParts( { "tail": "a" } )
		self.assertEqual( [ *self.avatar.parts ], [ "head", "left", "right", "chest" ] )

	def testReleasedParts ( self ):
		self.avatar.removeChildren( [ self.parts[ "left" ].UUID ] )
		self.registry.addModule( "ObjectModule" ).addChildren( [ self.parts[ "right" ].UUID ] )
		self.registry.removeModule( self.parts[ "head" ].UUID )
		self.assertEqual( self.avatar.parts, { "head": None, "left": None, "right": None, "chest": self.parts[ "chest" ].UUID } )

	def testPose ( self ):
		self.parts[ "left" ].updateTransform( { "scale": [ 0.1, 0.1, 0.1 ] } )
		pose = { "translation": [ 1, 2, 3 ], "rotation": [ 0, 0, 0, 1 ] }
		self.avatar.updatePose( { "head": pose, "left": pose }, True )
		self.assertEqual( commandsOf( self.outputs ), [ "UPDATE_POSE" ] )
		self.assertEqual( self.parts[ "left" ].transform, { **pose, "scale": [ 0.1, 0.1, 0.1 ] } )
		self.assertEqual( self.parts[ "right" ].transform[ "translation" ], [ 0, 0, 0 ] )
		self.avatar.updatePose( { "left": None } )
		self.assertEqual( self.avatar.tracked, { "head": True, "left": False, "right": False } )

	def testChest ( self ):
		half = math.sqrt( 0.5 )
		pitch = math.pi / 8
		for rotation, expected in (
			( [ math.sin( pitch ), 0, 0, math.cos( pitch ) ], [ 0, 0, 0, 1 ] ),
			( [ 0, half, 0, half ], [ 0, half, 0, half ] )
		):
			self.avatar.updatePose( { "head": { "translation": [ 1, 1.6, 2 ], "rotation": rotation } } )
			chest = self.parts[ "chest" ].transform
			self.assertEqual( chest[ "translation" ], [ 1, 1.6, 2 ] )
			for value, expectedValue in zip( chest[ "rotation" ], expected ):
				self.assertAlmostEqual( value, expectedValue )


class AudioTest ( unittest.TestCase ):
	"""
	Playback.
	"""

	data = { "name": "a.mp3", "type": "audio/mpeg", "data": "data:audio/mpeg;base64,AAAA", "duration": 10 }

	def setUp ( self ):
		self.module, _, self.outputs = createModule( "AudioModule" )
		self.module.setData( self.data )

	def playSince ( self, seconds: float ) -> None:
		"""
		:param seconds: time since the playback started
		"""
		self.module.setPlayback( { "playing": True, "offset": 0, "startTime": now( ) - seconds * 1000 } )

	def testPlayPauseStop ( self ):
		self.playSince( 3 )
		self.module.play( False )
		self.assertIsNone( self.module.playback[ "startTime" ] )
		self.assertAlmostEqual( self.module.playback[ "offset" ], 3, delta=0.1 )
		self.module.play( )
		self.assertAlmostEqual( self.module.playback[ "offset" ], 3, delta=0.1 )
		self.module.stop( )
		self.assertEqual( self.module.playback, { "playing": False, "offset": 0, "startTime": None } )

	def testEnd ( self ):
		self.playSince( 13 )
		self.assertTrue( self.module.ended )
		self.assertEqual( self.module.currentTime, 10 )
		self.module.setLoop( True )
		self.assertFalse( self.module.ended )
		self.assertAlmostEqual( self.module.currentTime, 3, delta=0.1 )
		self.module.setLoop( False )
		self.module.play( )
		self.assertEqual( self.module.playback[ "offset" ], 0 )

	def testLocalChangesWhilePlaying ( self ):
		self.module.setLoop( True )
		self.playSince( 13 )
		self.module.setLoop( False, True )
		self.assertEqual( commandsOf( self.outputs ), [ "PLAY", "SET_LOOP" ] )
		self.assertAlmostEqual( self.outputs[ 0 ][ "data" ][ "offset" ], 3, delta=0.1 )
		self.outputs.clear( )
		self.module.setData( self.data, True )
		self.assertEqual( commandsOf( self.outputs ), [ "PLAY", "SET_DATA" ] )
		self.assertFalse( self.module.playing )

	def testReceivedAsSent ( self ):
		playback = { "playing": True, "offset": 4, "startTime": 1000 }
		inputCommand( self.module, "PLAY", playback )
		inputCommand( self.module, "SET_LOOP", { "loop": True } )
		inputCommand( self.module, "SET_DATA", { "data": self.data } )
		self.assertEqual( self.module.playback, playback )
		self.assertEqual( self.outputs, [ ] )

	def testPositional ( self ):
		module, _, outputs = createModule( "PositionalAudioModule" )
		with self.assertLogs( "SyncModules", "WARNING" ):
			module.setDistanceModel( "cubic", True )
		module.showHelper( False )
		self.assertEqual( ( module.distanceModel, module.helperVisible, outputs ), ( "inverse", False, [ ] ) )
		module.setDirectionalCone( { "outerGain": 0.5 } )
		self.assertEqual( module.cone, { "innerAngle": 360, "outerAngle": 360, "outerGain": 0.5 } )


class MenuModulesTest ( unittest.TestCase ):
	"""
	Menu modules, BooleanModule and ColorModule, from the Modules.test.js "Menu modules" block.
	"""

	def testBooleanCoerces ( self ):
		for type in ( "BooleanModule", "ToggleModule" ):
			module, _, outputs = createModule( type )
			module.setValue( 1, True )
			self.assertIs( module.value, True )
			inputCommand( module, "SET_VALUE", { } )
			self.assertIs( module.value, False )
			self.assertEqual( commandsOf( outputs ), [ "SET_VALUE" ] )

	def testColorMissingComponents ( self ):
		for type in ( "ColorModule", "ColorPickerModule" ):
			module, _, _ = createModule( type )
			module.setColor( [ 0.5 ] )
			self.assertEqual( module.color, [ 0.5, 0, 0, 0 ] )
			module.color[ 0 ] = 9
			self.assertEqual( module.color[ 0 ], 0.5 )

	def testMenuAttachDetach ( self ):
		module, _, outputs = createModule( "MenuModule" )
		a, b, c = "a", "b", "c"
		module.attachModules( [ a, b, a, module.UUID ], True )
		module.attachModules( [ b ], True )
		module.detachModules( [ c ], True )
		module.detachModules( [ a ], True )
		self.assertEqual( module.modules, [ b ] )
		self.assertEqual( [ ( p[ "command" ], p[ "data" ] ) for p in outputs ],
			[ ( "ATTACH_MODULES", { "UUIDs": [ a, b ] } ), ( "DETACH_MODULES", { "UUIDs": [ a ] } ) ] )

	def testMenuSetStateReplaces ( self ):
		module, _, outputs = createModule( "MenuModule" )
		module.attachModules( [ "a", "b" ] )
		module.setState( { "modules": [ "c", "a" ] } )
		self.assertEqual( module.modules, [ "c", "a" ] )
		inputCommand( module, "ATTACH_MODULES", { "UUIDs": [ "b" ] } )
		inputCommand( module, "DETACH_MODULES", { "UUIDs": [ "c" ] } )
		self.assertEqual( ( module.modules, outputs ), ( [ "a", "b" ], [ ] ) )

	def testSliderPartialRange ( self ):
		module, _, _ = createModule( "SliderModule" )
		module.setRange( { "max": 10 } )
		module.updateValue( 20 )
		copy, _, _ = createModule( "SliderModule" )
		copy.setState( json.loads( toJSON( module.getState( ) ) ) )
		self.assertEqual( ( copy.min, copy.max, copy.step, copy.value ), ( 0, 10, 0, 20 ) )

	def testSelector ( self ):
		module, _, _ = createModule( "SelectorModule" )
		self.assertIsNone( module.selected )
		module.select( "option" )
		inputCommand( module, "SELECT", { } )
		self.assertIsNone( module.selected )
		module.addText( "a" )
		module.select( "option" )
		copy, _, _ = createModule( "SelectorModule" )
		copy.setState( json.loads( toJSON( module.getState( ) ) ) )
		self.assertEqual( ( copy.selected, len( copy.getState( )[ "textLogs" ] ) ), ( "option", 1 ) )
