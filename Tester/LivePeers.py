import json
import time
from typing import Callable

from ClientManager import ClientManager
from SyncModulesPython import newUUID, toJSON

from .LocalPeers import Peer


class LiveClient ( ClientManager ):
	"""
	ClientManager keeping the module payloads it sends and receives in a Peer.
	"""

	def __init__ ( self, name: str, instanceUUID: str ):
		"""
		:param name: display name
		:param instanceUUID: instance joined on connection, None: none
		"""
		super( ).__init__( instanceUUID )
		self.peer = Peer( name, self.modulesRegistry )

	def _sendModulePayload ( self, payload: dict ) -> None:
		if self.instanceUUID is not None:
			self.peer.sent.append( json.loads( toJSON( payload ) ) )
		super( )._sendModulePayload( payload )

	def _onModuleMessage ( self, payload: dict ) -> None:
		self.peer.received.append( payload )
		super( )._onModuleMessage( payload )


class LivePeers:
	"""
	Same as LocalPeers through a running SyncModules_Server: one connection per registry.
	Uses its own instance on the server, removed by close( ).
	"""

	timeout = 3 ### seconds

	def __init__ ( self, url: str="ws://localhost", port: int=3000 ):
		"""
		:param url: ws:// or wss://, without port
		:param port: server port
		"""
		self._url = url
		self._port = port
		self._instanceUUID = newUUID( )
		self._clients = [ ]

	@property
	def peers ( self ) -> list:
		return [ client.peer for client in self._clients ]

	def addPeer ( self ) -> Peer:
		"""
		Connects a peer to the instance.

		:return: peer
		:raises ConnectionError: if the instance cannot be joined
		"""
		first = len( self._clients ) == 0
		client = LiveClient( f"peer{ len( self._clients ) }", None if first else self._instanceUUID )
		client.connect( self._url, self._port )
		self._clients.append( client )

		if first and self.waitUntil( lambda: len( client.instancesList ) > 0 ):
			client.addInstance( self._instanceUUID )
			self.waitUntil( lambda: self._instanceUUID in client.instancesList )
			client.joinInstance( self._instanceUUID )

		### the server answers with the state of its registry
		if not self.waitUntil( lambda: client.instanceUUID == self._instanceUUID and len( client.peer.received ) > 0 ):
			raise ConnectionError( f"LivePeers - cannot join an instance on { self._url }:{ self._port }" )

		return client.peer

	def update ( self ) -> None:
		"""
		Applies the messages received by every peer.
		"""
		for client in self._clients:
			client.update( )

	def waitUntil ( self, condition: Callable ) -> bool:
		"""
		:param condition: function( ), returns a bool
		:return: True as soon as the condition is, False after the timeout
		"""
		end = time.monotonic( ) + self.timeout
		while time.monotonic( ) < end:
			self.update( )
			if condition( ):
				return True
			time.sleep( 0.002 )
		return False

	def close ( self ) -> None:
		"""
		Removes the instance from the server and disconnects every peer.
		"""
		if self._clients:
			self._clients[ 0 ].removeInstance( self._instanceUUID )
		for client in self._clients:
			client.disconnect( self.timeout )
		self._clients.clear( )
