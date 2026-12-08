import copy
import json
import pathlib
import re
import unittest

from SyncModulesPython import ModuleTypes, ModulesRegistry, toJSON

FIXTURES = json.loads( ( pathlib.Path( __file__ ).parent / "fixtures" / "wire.json" ).read_text( encoding="utf-8" ) )

UUID_PATTERN = re.compile( r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}" )


def fixedUUID ( n: int ) -> str:
	"""
	:param n: number
	:return: UUID used by the JS scenarios
	"""
	return f"00000000-0000-4000-8000-{ n:012d}"


MATRIX = [ 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 2, 3, 1 ]

### changes of WireScenarios.js: scenario name -> { step name: function( module ) }, same order as the fixtures
STEPS = {
	"ModuleCore": { "setLabel": lambda m: m.setLabel( "core label", True ) },
	"ScalarModule": {
		"updateValue": lambda m: m.updateValue( 3.5, True ),
		"setLabel": lambda m: m.setLabel( "scalar label", True )
	},
	"Vector3Module": { "updateVector": lambda m: m.updateVector( [ 1, 2, 3 ], True ) },
	"TextModule": { "updateText": lambda m: m.updateText( "hello", True ) },
	"TriggerModule": { "trigger": lambda m: m.trigger( True ) },
	"SwitchModule": { "toggle": lambda m: m.toggle( True, True ) },
	"TransformModule": {
		"updateTransform": lambda m: m.updateTransform( { "translation": [ 1, 2, 3 ], "rotation": [ 0, 0, 0.5, 0.5 ], "scale": [ 2, 2, 2 ] }, True )
	},
	"CameraModule": {
		"updateTransform": lambda m: m.updateTransform( { "translation": [ 0, 1, 5 ] }, True ),
		"updateCamera": lambda m: m.updateCamera( { "fov": 60, "aspect": 1.5, "near": 0.5, "far": 100 }, True )
	},
	"TextLogModule": {
		"addText first": lambda m: m.addText( "first", True ),
		"addText second": lambda m: m.addText( "second", True ),
		"updateText": lambda m: m.updateText( { "UUID": m.textLogs[ 0 ][ "UUID" ], "text": "first edited" }, True ),
		"removeText": lambda m: m.removeText( { "UUID": m.textLogs[ 1 ][ "UUID" ] }, True ),
		"addText third": lambda m: m.addText( "third", True )
	},
	"TextLogModule clear": {
		"addText": lambda m: m.addText( "cleared", True ),
		"clear": lambda m: m.clear( True )
	},
	"LineModule": { "updateLine": lambda m: m.updateLine( { "origin": [ 1, 2, 3 ], "end": [ 4, 5, 6 ] }, True ) },
	"AmbientLightModule": {
		"setColor": lambda m: m.setColor( [ 0.5, 0.25, 1 ], True ),
		"setIntensity": lambda m: m.setIntensity( 2, True )
	},
	"PointLightModule": {
		"updateTransform": lambda m: m.updateTransform( { "translation": [ 1, 1, 1 ] }, True ),
		"setColor": lambda m: m.setColor( [ 1, 0.5, 0 ], True ),
		"setIntensity": lambda m: m.setIntensity( 3, True ),
		"setDistance": lambda m: m.setDistance( 10, True ),
		"setDecay": lambda m: m.setDecay( 1, True )
	},
	"SpotLightModule": {
		"setDistance": lambda m: m.setDistance( 20, True ),
		"setPenumbra": lambda m: m.setPenumbra( 0.5, True ),
		"setAngle": lambda m: m.setAngle( 0.25, True )
	},
	"DirectionalLightModule": {
		"setTarget": lambda m: m.setTarget( [ 1, 0, 0 ], True ),
		"setIntensity": lambda m: m.setIntensity( 0.5, True )
	},
	"ObjectModule": {
		"updateTransform": lambda m: m.updateTransform( { "translation": [ 0, 2, 0 ] }, True ),
		"addChildren": lambda m: m.addChildren( [ fixedUUID( 900 ) ], True ),
		"removeChildren": lambda m: m.removeChildren( [ fixedUUID( 900 ) ], True ),
		"addChildren again": lambda m: m.addChildren( [ fixedUUID( 900 ) ], True )
	},
	"OPrimitiveModule": {
		"setPrimitive": lambda m: m.setPrimitive( "Cube", True ),
		"setColor": lambda m: m.setColor( [ 1, 0, 0, 1 ], True )
	},
	"MeshModule": {
		"setData": lambda m: m.setData( { "positions": [ 0, 0, 0, 1, 0, 0, 0, 1, 0 ], "indices": [ 0, 1, 2 ] }, True )
	},
	"DisplaysModule": {
		"addDisplay": lambda m: m.addDisplay( { "label": "display", "UUID": fixedUUID( 901 ), "corners": [ [ 0, 0, 0 ], [ 1, 0, 0 ], [ 0, 1, 0 ], [ 1, 1, 0 ] ] }, True ),
		"setMatrices": lambda m: m.setMatrices( { "UUID": fixedUUID( 901 ), "view": MATRIX, "projection": MATRIX }, True )
	},
	"ImageModule": { "setImage": lambda m: m.setImage( "data:image/png;base64,AAAA", True ) },
	"Image360Module": { "setImage": lambda m: m.setImage( "data:image/png;base64,BBBB", True ) },
}


class WireTest ( unittest.TestCase ):
	"""
	Compatibility with the payloads recorded from JS, from WireCompat.test.js.
	fixtures/wire.json is a copy of the one of SyncModules_TestClient, its legacy types are skipped.
	"""

	def testEveryFixtureIsUsed ( self ):
		names = [ name for name, steps in FIXTURES.items( ) if ModuleTypes.has( steps[ 0 ][ "payloads" ][ 0 ][ "data" ][ "type" ] ) ]
		self.assertEqual( sorted( names ), sorted( STEPS ) )

	def testSendsTheRecordedPayloads ( self ):
		for name, steps in STEPS.items( ):
			outputs = [ ]
			registry = self.createRegistry( outputs )
			tokens = { }
			module = None

			for recorded in FIXTURES[ name ]:
				with self.subTest( f"{ name } { recorded[ 'step' ] }" ):
					outputs.clear( )
					step = recorded[ "step" ]
					if step == "add":
						data = recorded[ "payloads" ][ 0 ][ "data" ]
						module = registry.addModule( data[ "type" ], data[ "UUID" ], True )
					elif step == "state":
						outputs.append( module.outputState( ) )
					elif step == "remove":
						registry.removeModule( module.UUID, True )
					else:
						steps[ step ]( module )

					payloads = self.normalize( json.loads( toJSON( outputs ) ), tokens )
					self.assertEqual( len( payloads ), len( recorded[ "payloads" ] ) )
					for payload, expected in zip( payloads, recorded[ "payloads" ] ):
						self.assertEqual( payload[ "command" ], expected[ "command" ] )
						self.assertEqual( payload[ "moduleUUID" ], expected[ "moduleUUID" ] )
						self.assertContains( payload[ "data" ], expected[ "data" ] )

	def testAppliesTheRecordedPayloads ( self ):
		for name in STEPS:
			steps = FIXTURES[ name ]
			state = next( step for step in steps if step[ "step" ] == "state" )[ "payloads" ][ 0 ]

			for title, skipped in (
				( "commands", lambda step: step in ( "state", "remove" ) ),
				( "late join", lambda step: step not in ( "add", "state" ) )
			):
				with self.subTest( f"{ name } { title }" ):
					outputs = [ ]
					registry = self.createRegistry( outputs )
					for step in steps:
						if not skipped( step[ "step" ] ):
							for payload in step[ "payloads" ]:
								registry.getModule( payload[ "moduleUUID" ] ).input( copy.deepcopy( payload ) )

					self.assertContains( registry.getModule( state[ "moduleUUID" ] ).getState( ), state[ "data" ] )
					self.assertEqual( outputs, [ ] )

	def createRegistry ( self, outputs: list ) -> ModulesRegistry:
		"""
		:param outputs: receives the payloads
		:return: registry with the child used by the ObjectModule scenario
		"""
		registry = ModulesRegistry( outputs.append )
		registry.addModule( "ObjectModule", fixedUUID( 900 ) )
		return registry

	def normalize ( self, value, tokens: dict ):
		"""
		Replaces the random UUIDs by the tokens used in the fixtures.

		:param value: JSON value
		:param tokens: UUID -> token, shared by the steps of a scenario
		:return: copy
		"""
		if isinstance( value, str ) and UUID_PATTERN.fullmatch( value ) and not value.startswith( "00000000-0000-" ):
			return tokens.setdefault( value, f"<uuid:{ len( tokens ) }>" )
		if isinstance( value, list ):
			return [ self.normalize( item, tokens ) for item in value ]
		if isinstance( value, dict ):
			return { key: self.normalize( item, tokens ) for key, item in value.items( ) }
		return value

	def assertContains ( self, actual, expected ) -> None:
		"""
		Like assertEqual, with more keys allowed in the objects ( ex: lock, added after the recording ).

		:param actual: JSON value
		:param expected: JSON value
		"""
		if isinstance( expected, dict ):
			for key, value in expected.items( ):
				self.assertIn( key, actual )
				self.assertContains( actual[ key ], value )
		elif isinstance( expected, list ):
			self.assertEqual( len( actual ), len( expected ) )
			for actualItem, item in zip( actual, expected ):
				self.assertContains( actualItem, item )
		else:
			self.assertEqual( actual, expected )
