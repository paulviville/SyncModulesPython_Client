"""
Python harness: SyncModulesPython behind the tester protocol ( Protocol/SPEC.md §8 ).
JSON lines on stdin / stdout, logs on stderr. Port of JS/SyncModules_Tester/harness/js.js.

	python harness.py

Run by the JS tester:

	node index.js --modules -- python ../../Python/SyncModulesPython_Client/harness.py
"""

import json
import logging
import sys
import threading

from SyncModulesPython import ModulesRegistry
from SyncModulesPython.Core import utils
from SyncModulesPython.Core.utils import toJSON

### module logs ( input failures ) must not reach stdout
logging.basicConfig( stream=sys.stderr, level=logging.WARNING )


class Harness:
	"""
	One harness session: a registry, a clock and an optional connection to a server.
	"""

	ops = [ "reset", "add", "call", "input", "outputState", "remove", "state", "count", "connect", "system", "poll", "disconnect", "bye" ]

	def __init__ ( self ):
		self._registry = None
		self._sends = [ ] ### payloads sent since the last reply
		self._clock = None ### ms, clock used outside of requests with now
		self._socket = None ### websockets sync connection
		self._UUID = None
		self._received = [ ] ### messages received since the last poll

		### requests and received messages run one at a time, as on the JS event loop
		self._lock = threading.RLock( )

		self.reset( { } )

	def _atTime ( self, now, fn ):
		"""
		Runs fn with the clock pinned to now ( or to the reset clock ), real clock if both are None.

		:param now: ms or None
		:param fn: function( )
		:return: fn result
		"""
		time = now if now is not None else self._clock
		if time is None:
			return fn( )

		utils.setClock( lambda: time )
		try:
			return fn( )
		finally:
			utils.setClock( None )

	def _output ( self, payload: dict ) -> None:
		"""
		Registry output: kept for the reply, and sent to the server when connected.

		:param payload: module payload
		"""
		self._sends.append( payload )
		if self._socket is not None:
			try:
				self._socket.send( toJSON( { "scope": "MODULE", "senderUUID": self._UUID, "payload": payload } ) )
			except Exception:
				logging.exception( "harness: send failed" )

	def _module ( self, moduleUUID: str ):
		"""
		:raises LookupError: if the module is missing
		"""
		module = self._registry.getModule( moduleUUID )
		if module is None:
			raise LookupError( f"no module { moduleUUID }" )
		return module

	def reset ( self, request: dict ) -> None:
		self._registry = ModulesRegistry( lambda payload: self._output( payload ) )
		self._clock = request.get( "now" )
		for extra in request.get( "extraModules" ) or [ ]:
			self._registry.addModule( extra[ "type" ], extra[ "UUID" ] )

	def add ( self, request: dict ) -> None:
		self._registry.addModule( request[ "type" ], request[ "moduleUUID" ], request.get( "sync" ) is True )

	def call ( self, request: dict ) -> None:
		module = self._module( request[ "moduleUUID" ] )
		method = getattr( module, request[ "call" ], None )
		if not callable( method ):
			raise AttributeError( f"no method { request[ 'call' ] }" )
		self._atTime( request.get( "now" ), lambda: method( *request.get( "args", [ ] ) ) )

	def input ( self, request: dict ) -> None:
		payload = request[ "payload" ]
		module = self._registry.getModule( payload.get( "moduleUUID" ) )
		if module is not None:
			self._atTime( request.get( "now" ), lambda: module.input( payload ) )

	def outputState ( self, request: dict ) -> None:
		self._sends.append( self._module( request[ "moduleUUID" ] ).outputState( ) )

	def remove ( self, request: dict ) -> None:
		self._registry.removeModule( request[ "moduleUUID" ], request.get( "sync" ) is True )

	def state ( self, request: dict ) -> dict:
		module = self._registry.getModule( request[ "moduleUUID" ] )
		if module is None:
			return { "state": None }
		return { "state": json.loads( toJSON( module.getState( ) ) ) }

	def count ( self, request: dict ) -> dict:
		### the registry lists itself in its own state
		return { "modules": len( self._registry.getState( ).get( "modulesData" ) or [ ] ) }

	def connect ( self, request: dict ) -> None:
		from websockets.sync.client import connect

		self._UUID = request[ "UUID" ]
		try:
			socket = connect( request[ "url" ], max_size=None )
		except Exception as error:
			raise ConnectionError( f"cannot connect to { request[ 'url' ] }" ) from error

		self._socket = socket
		socket.send( toJSON( { "UUID": self._UUID } ) )
		threading.Thread( target=self._receiveLoop, args=( socket, ), daemon=True ).start( )

	def _receiveLoop ( self, socket ) -> None:
		"""
		Reads the socket until it closes, applying each message under the lock.
		"""
		try:
			for text in socket:
				with self._lock:
					self._receive( json.loads( text ) )
		except Exception:
			pass

	def _receive ( self, message: dict ) -> None:
		"""
		:param message: `{ scope, senderUUID, payload }`
		"""
		self._received.append( message )
		if message.get( "scope" ) == "MODULE":
			try:
				self.input( { "payload": message[ "payload" ] } )
			except Exception:
				logging.exception( "harness: input failed" )

	def system ( self, request: dict ) -> None:
		if self._socket is None:
			raise ConnectionError( "not connected" )
		self._socket.send( toJSON( {
			"scope": "SYSTEM",
			"senderUUID": self._UUID,
			"payload": { "command": request.get( "command" ), "data": request.get( "data" ) }
		} ) )

	def poll ( self, request: dict ) -> dict:
		received = self._received
		self._received = [ ]
		return { "received": received }

	def disconnect ( self, request: dict=None ) -> None:
		socket = self._socket
		self._socket = None
		if socket is not None:
			socket.close( )

	def handle ( self, request: dict ) -> dict:
		"""
		Runs one request and builds its reply.

		:param request: `{ id, op, ...fields }`
		:return: `{ id, threw, error?, sends, ...fields }`
		"""
		with self._lock:
			op = request.get( "op" )
			fields = { }
			error = None
			try:
				if op not in self.ops:
					raise ValueError( f"unknown op { op }" )
				if op != "bye":
					fields = getattr( self, op )( request ) or { }
			except Exception as exception:
				error = f"{ type( exception ).__name__ }: { exception }"

			sends = self._sends
			self._sends = [ ]
			reply = { "id": request.get( "id" ), "threw": error is not None, "sends": sends, **fields }
			if error is not None:
				reply[ "error" ] = error
			return reply


def main ( ) -> None:
	sys.stdin.reconfigure( encoding="utf-8" )
	harness = Harness( )
	for line in sys.stdin:
		if not line.strip( ):
			continue
		request = json.loads( line )
		sys.stdout.write( toJSON( harness.handle( request ) ) + "\n" )
		sys.stdout.flush( )
		if request.get( "op" ) == "bye":
			break
	harness.disconnect( )


if __name__ == "__main__":
	main( )
