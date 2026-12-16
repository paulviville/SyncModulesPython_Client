import json
from typing import Callable

from SyncModulesPython import ModuleCore, ModuleTypes, ModulesRegistry, toJSON
from SyncModulesPython.Core.utils import constantsValues

from .LocalPeers import Peer
from .scenarios import SCENARIOS


### properties that differ between peers, or with the time
LOCAL_PROPERTIES = { "registry", "localUUID", "pongs", "helperVisible", "currentTime", "ended" }


def properties ( module: ModuleCore ) -> dict:
	"""
	:param module: module of a peer
	:return: name -> value of its shared properties: a field forgotten in getState is still compared
	"""
	names = [ name for name in dir( type( module ) ) if isinstance( getattr( type( module ), name ), property ) ]
	return { name: getattr( module, name ) for name in names if name not in LOCAL_PROPERTIES }


def snapshot ( registry: ModulesRegistry ) -> dict:
	"""
	:param registry: registry of a peer
	:return: UUID -> type, state and properties of every module, as sent on the network
	"""
	return {
		UUID: {
			"type": module.type,
			"state": json.loads( toJSON( module.getState( ) ) ),
			"properties": json.loads( toJSON( properties( module ) ) )
		}
		for UUID, module in registry.modules.items( ) if module is not registry
	}


def difference ( expected: dict, actual: dict ) -> str:
	"""
	:param expected: snapshot
	:param actual: snapshot
	:return: first difference, shortened
	"""
	for UUID in { **expected, **actual }:
		if UUID not in actual:
			return f"missing { expected[ UUID ][ 'type' ] }"
		if UUID not in expected:
			return f"unexpected { actual[ UUID ][ 'type' ] }"
		for part in ( "state", "properties" ):
			expectedPart, actualPart = expected[ UUID ][ part ], actual[ UUID ][ part ]
			for name in { **expectedPart, **actualPart }:
				if expectedPart.get( name ) != actualPart.get( name ):
					return f"{ part } { name }: expected { str( expectedPart.get( name ) )[ : 100 ] }, got { str( actualPart.get( name ) )[ : 100 ] }"
	return "same state, too late"


class ModulesTester:
	"""
	Tests every module type with several registries in this process:

	- sync: each change made by one registry reaches the others, which end with the same modules and
	  states, and send nothing back,
	- late join: a registry joining afterwards gets the same modules and states,
	- removal: the module is removed everywhere.
	"""

	peersCount = 3 ### registries joined from the start, the late one comes in addition

	def __init__ ( self, createPeers: Callable ):
		"""
		:param createPeers: function( ), returns a new LocalPeers or LivePeers
		"""
		self._createPeers = createPeers

	def run ( self, filter: str="" ) -> bool:
		"""
		Tests the types and prints the results.

		:param filter: only test the types containing this text
		:return: True if every type passed
		"""
		types = [ type for type in ModuleTypes.list( ) if filter.lower( ) in type.lower( ) ]
		passed = 0

		for type in types:
			errors = self.testType( type )
			print( f"{ 'FAIL' if errors else 'ok  ' }  { type }", flush=True )
			for error in errors:
				print( f"      { error }" )
			if not errors:
				passed += 1

		print( f"\n{ passed } / { len( types ) } types passed" )
		return passed == len( types ) and passed > 0

	def testType ( self, type: str ) -> list:
		"""
		:param type: module type
		:return: errors, empty if passed
		"""
		if type not in SCENARIOS:
			return [ "no scenario" ]

		network = self._createPeers( )
		try:
			return self._testScenario( network, type )
		except RuntimeError as error:
			return [ str( error ) ]
		finally:
			network.close( )

	def _testScenario ( self, network, type: str ) -> list:
		"""
		:param network: LocalPeers or LivePeers, without peers
		:param type: module type
		:return: errors
		"""
		peers = [ network.addPeer( ) for _ in range( self.peersCount ) ]
		commands = set( ) ### sent during the scenario

		UUID = peers[ 0 ].registry.addModule( type, sync=True, label="tested" ).UUID
		errors = self._checkSync( network, peers[ 0 ], "addModule" )

		for i, ( name, run ) in enumerate( SCENARIOS[ type ] ):
			if errors:
				return errors

			for peer in peers:
				peer.sent.clear( )
				peer.received.clear( )

			sender = peers[ i % len( peers ) ]
			run( sender.registry.getModule( UUID ), sender.registry )
			errors = self._checkSync( network, sender, name )

			for peer in peers:
				answers = [ payload[ "command" ] for payload in peer.sent ]
				commands.update( answers )
				### only a ping is answered
				if peer is not sender and answers and not ( type == "PingModule" and answers == [ "PONG" ] ):
					errors.append( f"{ name }: { peer.name } sent back { answers }" )

		### the other peers and the server answer
		if type == "PingModule" and not network.waitUntil( lambda: len( peers[ 0 ].registry.getModule( UUID ).pongs ) == self.peersCount ):
			errors.append( "ping: missing pongs" )

		### commands without handler ( GLTFModule SET_SCENE_GRAPH, CLEAR, declared but unused in JS ) cannot be tested
		Module = ModuleTypes.get( type )
		handled = { *Module( )._commandCallbacks }
		untested = { *constantsValues( Module.commands ) } - commands - { "ANY", "SET_STATE" } - ( { *constantsValues( Module.commands ) } - handled )
		if untested:
			errors.append( f"commands not in the scenario: { sorted( untested ) }" )

		late = network.addPeer( )
		expected = snapshot( peers[ 0 ].registry )
		if not network.waitUntil( lambda: snapshot( late.registry ) == expected ):
			errors.append( f"late join: { difference( expected, snapshot( late.registry ) ) }" )
			return errors

		late.sent.clear( )
		late.registry.removeModule( UUID, True )
		errors += self._checkSync( network, late, "removeModule" )
		if late.registry.getModule( UUID ) is not None:
			errors.append( "removeModule: not removed" )

		return errors

	def _checkSync ( self, network, sender: Peer, name: str ) -> list:
		"""
		Waits for the other peers to receive what sender sent, and to have the same modules.

		:param network: LocalPeers or LivePeers
		:param sender: peer that made the change
		:param name: step name
		:return: errors
		"""
		if not sender.sent:
			return [ f"{ name }: nothing sent" ]

		### without the states sent when joining, other peers may have joined later
		sent = [ payload for payload in sender.sent if payload[ "command" ] != "SET_STATE" ]
		expected = snapshot( sender.registry )
		errors = [ ]

		for peer in network.peers:
			if peer is sender:
				continue

			if not network.waitUntil( lambda: [ payload for payload in peer.received if payload in sent ] == sent ):
				errors.append( f"{ name }: { peer.name } did not receive the commands, in order" )
			elif not network.waitUntil( lambda: snapshot( peer.registry ) == expected ):
				errors.append( f"{ name }: { peer.name }, { difference( expected, snapshot( peer.registry ) ) }" )

		return errors
