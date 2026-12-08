import json
from collections import deque
from typing import Callable

from SyncModulesPython import ModulesRegistry, toJSON


class Peer:
	"""
	One registry of the tester, with the payloads it sent and received.
	"""

	def __init__ ( self, name: str, registry: ModulesRegistry=None ):
		"""
		:param name: display name
		:param registry: registry of the peer
		"""
		self.name = name
		self.registry = registry
		self.sent = [ ]
		self.received = [ ]


class LocalPeers:
	"""
	Several registries in memory, synchronized like SyncModules_Server does for one instance:

	- a server registry applies each payload, which is then given to every other peer,
	- what the server registry sends goes to every peer,
	- a joining peer gets the state of the server registry, then of each module, and sends its own.

	Every payload goes through JSON. Nothing is delivered until update( ).
	"""

	def __init__ ( self ):
		self.peers = [ ]
		self.server = ModulesRegistry( self._sendToAll )
		self._queue = deque( ) ### ( sender, receiver, JSON ), None is the server

	def addPeer ( self ) -> Peer:
		"""
		Adds a peer, joining the instance.

		:return: peer
		"""
		peer = Peer( f"peer{ len( self.peers ) }" )

		def send ( payload: dict ) -> None:
			peer.sent.append( json.loads( toJSON( payload ) ) )
			self._send( peer, None, payload )

		peer.registry = ModulesRegistry( send )
		self.peers.append( peer )

		for module in self.server.modules.values( ):
			self._send( None, peer, module.outputState( ) )
		self._send( peer, None, peer.registry.outputState( ) )

		return peer

	def update ( self ) -> None:
		"""
		Delivers the messages until there are none.

		:raises RuntimeError: if peers keep answering each other
		"""
		for _ in range( 10000 ):
			if not self._queue:
				return

			sender, receiver, message = self._queue.popleft( )
			payload = json.loads( message )

			if receiver is None:
				self._input( self.server, payload )
				for peer in self.peers:
					if peer is not sender:
						self._queue.append( ( sender, peer, message ) )
			else:
				receiver.received.append( payload )
				self._input( receiver.registry, payload )

		raise RuntimeError( "LocalPeers.update - too many messages, echo loop?" )

	def waitUntil ( self, condition: Callable ) -> bool:
		"""
		:param condition: function( ), returns a bool
		:return: value of the condition once every message is delivered
		"""
		self.update( )
		return condition( )

	def close ( self ) -> None:
		"""
		Nothing to release, same interface as LivePeers.
		"""

	def _input ( self, registry: ModulesRegistry, payload: dict ) -> None:
		"""
		:param registry: receiver
		:param payload: ignored if the module is unknown
		"""
		module = registry.getModule( payload[ "moduleUUID" ] )
		if module is not None:
			module.input( payload )

	def _send ( self, sender: Peer, receiver: Peer, payload: dict ) -> None:
		"""
		:param sender: None for the server
		:param receiver: None for the server
		:param payload: module payload
		"""
		self._queue.append( ( sender, receiver, toJSON( payload ) ) )

	def _sendToAll ( self, payload: dict ) -> None:
		"""
		:param payload: sent by the server registry
		"""
		for peer in self.peers:
			self._send( None, peer, payload )
