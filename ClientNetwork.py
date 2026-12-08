import logging
import queue
import threading
from typing import Callable

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

logger = logging.getLogger( "SyncModules" )


class ClientNetwork:
	"""
	WebSocket connection to SyncModules_Server. Messages sent while not connected are dropped.

	The socket lives in background threads. The callbacks are only called by update( ), in the thread
	calling it: call it regularly from the loop of the application ( Blender timer, DearPyGui render
	loop, OpenCV loop ... ). Messages are sent in order, without blocking.
	"""

	maxMessageSize = 100 * 1024 * 1024 ### bytes, same limit as the server ( default of websockets: 1 MiB )

	def __init__ ( self ):
		self._connection = None
		self._events = queue.Queue( ) ### ( connection, callback name, arguments ), filled by the threads
		self._callbacks = { }

	def connect ( self, url: str="ws://localhost", port: int=3000 ) -> None:
		"""
		Opens a connection, closing the previous one. Returns at once, onOpen or onError is called later.

		:param url: ws:// or wss://, without port
		:param port: server port
		"""
		logger.info( f"ClientNetwork - connect ( { url }:{ port } )" )

		self.disconnect( )

		self._connection = _Connection( f"{ url }:{ port }", self.maxMessageSize, self._events )
		self._connection.start( )

	def disconnect ( self, timeout: float=0 ) -> None:
		"""
		Closes the connection once the messages already given to send are sent.

		:param timeout: seconds to wait for it. Needed before the end of the program, which stops the threads
		"""
		if self._connection is not None:
			self._connection.close( timeout )

	@property
	def connected ( self ) -> bool:
		return self._connection is not None and self._connection.opened and not self._connection.closing

	def setCallbacks ( self, onOpen: Callable=None, onError: Callable=None, onClose: Callable=None, onMessage: Callable=None ) -> None:
		"""
		:param onOpen: function( )
		:param onError: function( error ), the connection failed. onClose is called next
		:param onClose: function( code, reason ), code is None if the connection was never open
		:param onMessage: function( message ), message is a string
		"""
		self._callbacks = { "onOpen": onOpen, "onError": onError, "onClose": onClose, "onMessage": onMessage }

	def send ( self, message: str ) -> None:
		"""
		:param message: dropped if not connected
		"""
		if self.connected:
			self._connection.send( message )

	def update ( self ) -> None:
		"""
		Calls the callbacks of everything that happened since the last update.
		"""
		for _ in range( self._events.qsize( ) ):
			connection, name, arguments = self._events.get( )

			### events of a replaced connection are ignored
			if connection is not self._connection:
				continue

			if name == "onOpen":
				logger.info( "ClientNetwork - connected" )
				connection.opened = True
			elif name == "onError":
				logger.error( f"ClientNetwork - { arguments[ 0 ] }" )
			elif name == "onClose":
				logger.info( f"ClientNetwork - closed { arguments }" )
				self._connection = None

			callback = self._callbacks.get( name )
			if callback is not None:
				callback( *arguments )


class _Connection:
	"""
	One socket and its threads: one receives, one sends.
	"""

	def __init__ ( self, uri: str, maxMessageSize: int, events: queue.Queue ):
		"""
		:param uri: server address
		:param maxMessageSize: bytes
		:param events: receives ( connection, callback name, arguments )
		"""
		self.opened = False ### set by ClientNetwork.update, with onOpen
		self.closing = False

		self._uri = uri
		self._maxMessageSize = maxMessageSize
		self._events = events
		self._messages = queue.Queue( ) ### to send, None closes the socket
		self._thread = threading.Thread( target=self._receiveLoop, daemon=True )

	def start ( self ) -> None:
		"""
		Opens the socket, in the receiving thread.
		"""
		self._thread.start( )

	def send ( self, message: str ) -> None:
		"""
		:param message: added to the messages to send
		"""
		self._messages.put( message )

	def close ( self, timeout: float ) -> None:
		"""
		:param timeout: seconds to wait for the end of the threads
		"""
		if not self.closing:
			self.closing = True
			self._messages.put( None )
		if timeout > 0:
			self._thread.join( timeout )

	def _receiveLoop ( self ) -> None:
		"""
		Receiving thread: opens the socket, starts the sending thread, receives until closed.
		"""
		try:
			socket = connect( self._uri, max_size=self._maxMessageSize )
		except Exception as error:
			self._emit( "onError", error )
			self._emit( "onClose", None, "" )
			return

		self._emit( "onOpen" )
		sender = threading.Thread( target=self._sendLoop, args=( socket, ), daemon=True )
		sender.start( )

		try:
			for message in socket:
				self._emit( "onMessage", message )
		except ConnectionClosed:
			pass

		self._messages.put( None )
		sender.join( )
		self._emit( "onClose", socket.protocol.close_code, socket.protocol.close_reason )

	def _sendLoop ( self, socket ) -> None:
		"""
		Sending thread: sends the messages in order, closes the socket on None.

		:param socket: open websocket
		"""
		try:
			for message in iter( self._messages.get, None ):
				socket.send( message )
		except ConnectionClosed:
			pass
		socket.close( )

	def _emit ( self, name: str, *arguments ) -> None:
		"""
		:param name: callback name
		:param arguments: callback arguments
		"""
		self._events.put( ( self, name, arguments ) )
