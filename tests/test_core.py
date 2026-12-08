import json
import math
import unittest

from SyncModulesPython import ModuleCore, ModuleTypes, ModulesRegistry, ScalarModule, newUUID, toJSON
from SyncModulesPython.Core.TemplateModule import TemplateModule
from SyncModulesPython.Core.utils import components, toPlain

from .utils import createModule, inputCommand


class CoreTest ( unittest.TestCase ):
	"""
	ModuleCore, ModulesRegistry and ModuleTypes, from Core.test.js and Listeners.test.js.
	"""

	def testInputDoesNotRaise ( self ):
		module, _, _ = createModule( "Vector3Module" )
		with self.assertLogs( "SyncModules", "ERROR" ):
			inputCommand( module, module.commands.updateVector, { } )
		with self.assertLogs( "SyncModules", "WARNING" ):
			inputCommand( module, "UNKNOWN", { } )

	def testStates ( self ):
		for type in ModuleTypes.list( ):
			with self.subTest( type ):
				source, _, _ = createModule( type )
				source.setLabel( "source" )
				source.setLock( True )
				target, _, _ = createModule( type )
				target.setState( json.loads( toJSON( source.getState( ) ) ) )
				self.assertEqual( target.getState( ), source.getState( ) )

				### partial state, from an older peer
				target.setState( { } )
				self.assertEqual( target.getState( ), source.getState( ) )

	def testLabel ( self ):
		self.assertEqual( ScalarModule( ).label, "ScalarModule" )
		self.assertEqual( ScalarModule( label="mine" ).label, "mine" )

		registry = ModulesRegistry( )
		inputCommand( registry, registry.commands.addModule, { "type": "ScalarModule", "UUID": "a", "label": "remote" } )
		self.assertEqual( registry.getModule( "a" ).label, "remote" )

	def testChangeCallbacks ( self ):
		module, _, _ = createModule( "ScalarModule" )
		calls = [ ]
		module.setOnChange( module.commands.any, lambda data, change: calls.append( ( "any", data, change ) ) )
		module.setOnChange( module.commands.updateValue, lambda data, change: calls.append( ( "value", data, change ) ) )
		module.updateValue( 1 )
		self.assertEqual( calls, [ ( "value", { "value": 1 }, "UPDATE_VALUE" ), ( "any", { "value": 1 }, "UPDATE_VALUE" ) ] )

	def testUnsubscribe ( self ):
		module, _, _ = createModule( "ScalarModule" )
		calls = [ ]
		callback = lambda data, change: calls.append( data[ "value" ] )
		unsubscribe = module.setOnChange( module.commands.updateValue, callback )
		module.setOnChange( module.commands.updateValue, callback )

		module.updateValue( 1 )
		unsubscribe( )
		unsubscribe( )
		module.updateValue( 2 )
		self.assertTrue( module.removeOnChange( module.commands.updateValue, callback ) )
		self.assertFalse( module.removeOnChange( module.commands.updateValue, callback ) )
		module.updateValue( 3 )
		self.assertEqual( calls, [ 1, 1, 2 ] )

	def testCommandCallbacks ( self ):
		module, _, _ = createModule( "ScalarModule" )
		calls = [ ]
		unsubscribe = module.setOnCommand( module.commands.updateValue, lambda data: calls.append( data[ "value" ] ) )
		inputCommand( module, module.commands.updateValue, { "value": 1 } )
		unsubscribe( )
		inputCommand( module, module.commands.updateValue, { "value": 2 } )
		self.assertEqual( calls, [ 1 ] )
		self.assertEqual( module.value, 2 )

	def testRegistry ( self ):
		outputs = [ ]
		registry = ModulesRegistry( )
		module = registry.addModule( "ScalarModule" )
		self.assertIs( registry.addModule( "ScalarModule", module.UUID ), module )

		### reaches the existing modules
		registry.setOutputFn( outputs.append )
		module.updateValue( 4, True )
		self.assertEqual( len( outputs ), 1 )

		### a joining peer sends its own state, which does not clear the instance
		registry.setState( { "modulesData": [ ] } )
		self.assertIs( registry.getModule( module.UUID ), module )

		registry.removeModule( registry.UUID, True )
		self.assertIs( registry.getModule( registry.UUID ), registry )

		with self.assertLogs( "SyncModules", "WARNING" ):
			self.assertIsNone( registry.addModule( "GLTFModule", sync=True ) )
		self.assertEqual( len( outputs ), 1 )

	def testRemovedModule ( self ):
		module, registry, _ = createModule( "PointLightModule" )
		calls = [ ]
		module.setOnChange( module.commands.any, lambda data, change: calls.append( change ) )
		registry.setOnChange( registry.commands.removeModule, lambda data, change: calls.append( data[ "UUID" ] ) )
		registry.removeModule( module.UUID )
		calls.remove( module.UUID )
		calls.clear( )
		module.setIntensity( 5 )
		self.assertEqual( calls, [ ] )

	def testModuleTypes ( self ):
		ModuleTypes.register( ScalarModule )

		class FakeScalar ( ModuleCore ):
			type = "ScalarModule"

		with self.assertRaises( ValueError ):
			ModuleTypes.register( FakeScalar )
		self.assertIs( ModuleTypes.get( "ScalarModule" ), ScalarModule )
		self.assertFalse( ModuleTypes.has( "LightModule" ) )

	def testTemplate ( self ):
		outputs = [ ]
		module = TemplateModule( newUUID( ) )
		module.setOutputFn( outputs.append )
		module.templateMethod( "changed", True )
		self.assertEqual( outputs[ 0 ][ "data" ], { "templateProperty": "changed" } )

		copy = TemplateModule( )
		copy.setState( module.getState( ) )
		self.assertEqual( copy.templateProperty, "changed" )


class UtilsTest ( unittest.TestCase ):
	"""
	Conversions to plain values and JSON.
	"""

	def testComponents ( self ):
		self.assertEqual( components( ( 1, None ), 3, 1 ), [ 1, 1, 1 ] )
		self.assertEqual( components( [ math.nan, math.inf, 0, 5 ], 3, 1 ), [ 1, 1, 0 ] )

	def testToJSON ( self ):
		self.assertEqual( toJSON( { "a": [ 1, math.nan, { "b": -math.inf } ] } ), '{"a":[1,null,{"b":null}]}' )

	def testNumpy ( self ):
		try:
			import numpy
		except ImportError:
			self.skipTest( "numpy is not installed" )

		self.assertEqual( components( numpy.array( [ 1, 2, 3, 4 ], numpy.float32 ), 3 ), [ 1, 2, 3 ] )
		self.assertEqual( toPlain( { "a": numpy.eye( 2 ), "b": ( numpy.float32( 0.5 ), ) } ), { "a": [ [ 1, 0 ], [ 0, 1 ] ], "b": [ 0.5 ] } )

		module, _, outputs = createModule( "ScalarModule" )
		module.updateValue( numpy.float32( 0.5 ), True )
		self.assertEqual( json.loads( toJSON( outputs[ -1 ][ "data" ] ) ), { "value": 0.5 } )
