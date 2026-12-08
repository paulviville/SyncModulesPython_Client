import math
import os
import socket
import time
import unittest

try:
	from ClientManager import ClientManager
except ImportError:
	ClientManager = None ### websockets is not installed

from SyncModulesPython import newUUID
from Tester.ModulesTester import snapshot
from Tester.scenarios import SCENARIOS

PORT = int( os.environ.get( "SYNCMODULES_PORT", 3000 ) )


def serverRunning ( ) -> bool:
	"""
	:return: True if something listens on localhost:PORT
	"""
	try:
		socket.create_connection( ( "localhost", PORT ), 1 ).close( )
		return True
	except OSError:
		return False


@unittest.skipIf( ClientManager is None, "websockets is not installed" )
@unittest.skipUnless( serverRunning( ), f"no SyncModules_Server on localhost:{ PORT }" )
class ClientTest ( unittest.TestCase ):
	"""
	ClientNetwork and ClientManager with a running SyncModules_Server ( SYNCMODULES_PORT, 3000 by default ).
	Each test uses its own instance.
	"""

	def setUp ( self ):
		self.clients = [ ]
		self.instanceUUID = newUUID( )
		self.admin = self.connect( None )
		self.waitUntil( lambda: self.admin.instancesList )
		self.admin.addInstance( self.instanceUUID )
		self.waitUntil( lambda: self.instanceUUID in self.admin.instancesList )

	def tearDown ( self ):
		self.admin.removeInstance( self.instanceUUID )
		for client in self.clients:
			client.disconnect( 3 )

	def connect ( self, instanceUUID: str, prepare=None ):
		"""
		:param instanceUUID: instance to join, None: none
		:param prepare: function( registry ), called before connecting
		:return: ClientManager
		"""
		client = ClientManager( instanceUUID )
		if prepare is not None:
			prepare( client.modulesRegistry )
		client.connect( port=PORT )
		self.clients.append( client )
		return client

	def waitUntil ( self, condition ) -> None:
		"""
		:param condition: function( ), the test fails if it stays false
		"""
		end = time.monotonic( ) + 3
		while not condition( ):
			self.assertLess( time.monotonic( ), end, "timeout" )
			for client in self.clients:
				client.update( )
			time.sleep( 0.002 )

	def testModulesAddedBeforeJoining ( self ):
		"""
		The states sent when joining are understood by the server and the next clients.
		"""
		def prepare ( registry ) -> None:
			for type, steps in SCENARIOS.items( ):
				module = registry.addModule( type )
				for _, run in steps:
					run( module, registry )

		first = self.connect( self.instanceUUID, prepare )
		expected = snapshot( first.modulesRegistry )
		self.assertGreater( len( expected ), len( SCENARIOS ) )
		self.waitUntil( lambda: first.instanceUUID == self.instanceUUID )

		second = self.connect( self.instanceUUID )
		self.waitUntil( lambda: snapshot( second.modulesRegistry ) == expected )
		self.assertEqual( snapshot( first.modulesRegistry ), expected )

	def testLeaveAndJoinAgain ( self ):
		changes = [ ]
		client = self.connect( self.instanceUUID )
		client.setInstanceCallbacks( onInstanceChange=changes.append )
		self.waitUntil( lambda: client.instanceUUID is not None )
		UUID = client.modulesRegistry.addModule( "ScalarModule", sync=True ).UUID

		client.leaveInstance( )
		self.assertEqual( client.modulesRegistry.modulesList, [ client.modulesRegistry.UUID ] )
		client.joinInstance( self.instanceUUID )
		self.waitUntil( lambda: client.modulesRegistry.getModule( UUID ) is not None )
		self.assertEqual( changes, [ self.instanceUUID, None, self.instanceUUID ] )

		client.clearInstance( )
		self.waitUntil( lambda: client.modulesRegistry.getModule( UUID ) is None )

	def testRemovedInstance ( self ):
		client = self.connect( self.instanceUUID )
		self.waitUntil( lambda: client.instanceUUID is not None )
		self.admin.removeInstance( self.instanceUUID )
		self.waitUntil( lambda: client.instanceUUID is None )
		self.assertTrue( client.connected )

	def testReconnect ( self ):
		"""
		With and without disconnecting first.
		"""
		client = self.connect( self.instanceUUID )
		self.waitUntil( lambda: client.instanceUUID is not None )
		UUID = client.modulesRegistry.addModule( "ScalarModule", sync=True ).UUID
		added = [ ]
		client.modulesRegistry.setOnChange( client.modulesRegistry.commands.addModule, lambda data, change: added.append( data[ "UUID" ] ) )

		client.connect( port=PORT )
		self.waitUntil( lambda: added == [ UUID ] )

		client.disconnect( )
		self.assertFalse( client.connected )
		self.waitUntil( lambda: client.instanceUUID is None )
		client.connect( port=PORT )
		self.waitUntil( lambda: added == [ UUID, UUID ] )

	def testLastMessagesAreSentAndInOrder ( self ):
		receiver = self.connect( self.instanceUUID )
		sender = self.connect( self.instanceUUID )
		self.waitUntil( lambda: receiver.instanceUUID is not None and sender.instanceUUID is not None )
		module = sender.modulesRegistry.addModule( "ScalarModule", sync=True )
		self.waitUntil( lambda: receiver.modulesRegistry.getModule( module.UUID ) is not None )

		values = [ ]
		copy = receiver.modulesRegistry.getModule( module.UUID )
		copy.setOnChange( copy.commands.updateValue, lambda data, change: values.append( data[ "value" ] ) )
		for i in range( 1000 ):
			module.updateValue( i, True )
		module.updateValue( math.nan, True )
		sender.disconnect( 3 )
		self.waitUntil( lambda: len( values ) == 1001 )
		self.assertEqual( values, [ *range( 1000 ), None ] )
