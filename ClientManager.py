import json
import logging
from typing import Callable

from ClientNetwork import ClientNetwork
from SyncModulesPython import ModulesRegistry, newUUID, toJSON

logger = logging.getLogger( "SyncModules" )


class SCOPES:
	SYSTEM = "SYSTEM"
	MODULE = "MODULE"


class INSTANCE_COMMANDS:
	INSTANCE_LIST = "INSTANCE_LIST"
	INSTANCE_ADD = "INSTANCE_ADD"
	INSTANCE_REMOVE = "INSTANCE_REMOVE"
	INSTANCE_JOIN = "INSTANCE_JOIN"
	INSTANCE_LEAVE = "INSTANCE_LEAVE"
	INSTANCE_CLEAR = "INSTANCE_CLEAR"


### always exists on the server
DEFAULT_INSTANCE_UUID = "00000000-0000-0000-0000-000000000000"


class ClientManager:
	"""
	Client of SyncModules_Server: a ModulesRegistry and the instance it is shared in.

	Received messages are only applied by update( ): call it from the loop of the application.

	Modules added before joining an instance are sent when joining. Leaving an instance ( or losing
	the connection ) drops every module here, they stay on the server.
	"""

	def __init__ ( self, instanceUUID: str=DEFAULT_INSTANCE_UUID ):
		"""
		:param instanceUUID: instance joined on connection, the default one if it does not exist.
			None: join none, use joinInstance
		"""
		self._UUID = newUUID( )
		self._clientNetwork = ClientNetwork( )
		self._modulesRegistry = ModulesRegistry( self._sendModulePayload )

		self._instanceUUID = None ### joined instance
		self._preferredInstanceUUID = instanceUUID ### joined on connection
		self._joinOnList = False ### join on the first INSTANCE_LIST after connection
		self._instancesList = [ ]
		self._onInstancesList = None
		self._onInstanceChange = None

		self._clientNetwork.setCallbacks(
			onOpen=self._onOpen,
			onClose=self._onClose,
			onMessage=self._onMessage
		)

	@property
	def UUID ( self ) -> str:
		return self._UUID

	@property
	def modulesRegistry ( self ) -> ModulesRegistry:
		return self._modulesRegistry

	@property
	def connected ( self ) -> bool:
		return self._clientNetwork.connected

	@property
	def instanceUUID ( self ) -> str:
		"""
		:return: joined instance, None if none
		"""
		return self._instanceUUID

	@property
	def instancesList ( self ) -> list:
		"""
		:return: UUIDs of the instances on the server, copy
		"""
		return self._instancesList[ : ]

	def connect ( self, url: str="ws://localhost", port: int=3000 ) -> None:
		"""
		:param url: ws:// or wss://, without port
		:param port: server port
		"""
		self._clientNetwork.connect( url, port )

	def disconnect ( self, timeout: float=0 ) -> None:
		"""
		:param timeout: seconds to wait for the last messages to be sent, see ClientNetwork.disconnect
		"""
		self._clientNetwork.disconnect( timeout )

	def update ( self ) -> None:
		"""
		Applies the received messages.
		"""
		self._clientNetwork.update( )

	def setInstanceCallbacks ( self, onInstancesList: Callable=None, onInstanceChange: Callable=None ) -> None:
		"""
		:param onInstancesList: function( instancesList ), instances on the server
		:param onInstanceChange: function( instanceUUID ), joined instance, None when none
		"""
		self._onInstancesList = onInstancesList
		self._onInstanceChange = onInstanceChange

	def joinInstance ( self, instanceUUID: str ) -> None:
		"""
		Joins an instance, leaving the current one. Joined on connection if not connected.

		:param instanceUUID: existing instance
		"""
		self._preferredInstanceUUID = instanceUUID
		if not self.connected or instanceUUID == self._instanceUUID:
			return

		self.leaveInstance( )

		self._sendSystem( INSTANCE_COMMANDS.INSTANCE_JOIN, { "instanceUUID": instanceUUID, "userUUID": self._UUID } )
		self._setInstance( instanceUUID )

		### the server sends the instance state, this client sends its own modules
		for UUID in self._modulesRegistry.modulesList:
			self._sendModulePayload( self._modulesRegistry.getModule( UUID ).outputState( ) )

	def leaveInstance ( self ) -> None:
		"""
		Leaves the current instance, its modules are dropped here.
		"""
		if self._instanceUUID is None:
			return

		self._sendSystem( INSTANCE_COMMANDS.INSTANCE_LEAVE, { "instanceUUID": self._instanceUUID, "userUUID": self._UUID } )
		self._setInstance( None )

	def addInstance ( self, instanceUUID: str=None ) -> str:
		"""
		Adds an instance on the server. It can be joined once in instancesList.

		:param instanceUUID: random if omitted
		:return: instanceUUID
		"""
		if instanceUUID is None:
			instanceUUID = newUUID( )
		self._sendSystem( INSTANCE_COMMANDS.INSTANCE_ADD, { "instanceUUID": instanceUUID } )
		return instanceUUID

	def removeInstance ( self, instanceUUID: str ) -> None:
		"""
		Removes an instance from the server, its users leave it.

		:param instanceUUID: instance to remove
		"""
		self._sendSystem( INSTANCE_COMMANDS.INSTANCE_REMOVE, { "instanceUUID": instanceUUID } )

	def clearInstance ( self, instanceUUID: str=None ) -> None:
		"""
		Removes every module of an instance.

		:param instanceUUID: joined instance if omitted
		"""
		if instanceUUID is None:
			instanceUUID = self._instanceUUID
		if instanceUUID is not None:
			self._sendSystem( INSTANCE_COMMANDS.INSTANCE_CLEAR, { "instanceUUID": instanceUUID } )

	def _onOpen ( self ) -> None:
		"""
		Identifies. The server answers with INSTANCE_LIST, the preferred instance is joined then.
		"""
		### still set when connect was called while connected
		self._setInstance( None )

		self._joinOnList = True
		self._clientNetwork.send( toJSON( { "UUID": self._UUID } ) )

	def _onClose ( self, code: int, reason: str ) -> None:
		"""
		:param code: WebSocket close code
		:param reason: WebSocket close reason
		"""
		self._setInstance( None )
		self._setInstancesList( [ ] )

	def _sendMessage ( self, scope: str, payload: dict ) -> None:
		"""
		:param scope: one of SCOPES
		:param payload: scope dependent
		"""
		self._clientNetwork.send( toJSON( { "scope": scope, "senderUUID": self._UUID, "payload": payload } ) )

	def _sendSystem ( self, command: str, data: dict ) -> None:
		"""
		:param command: one of INSTANCE_COMMANDS
		:param data: command dependent
		"""
		self._sendMessage( SCOPES.SYSTEM, { "command": command, "data": data } )

	def _sendModulePayload ( self, payload: dict ) -> None:
		"""
		Module payloads are only sent while in an instance.

		:param payload: module payload
		"""
		if self._instanceUUID is not None:
			self._sendMessage( SCOPES.MODULE, payload )

	def _onMessage ( self, message: str ) -> None:
		"""
		:param message: JSON, `{ scope, senderUUID, payload }`
		"""
		try:
			messageData = json.loads( message )
			scope = messageData[ "scope" ]
			payload = messageData[ "payload" ]
		except ( ValueError, KeyError, TypeError ):
			logger.warning( "ClientManager - malformed message, ignored" )
			return

		if scope == SCOPES.SYSTEM:
			self._onSystemMessage( payload )
		elif scope == SCOPES.MODULE:
			self._onModuleMessage( payload )

	def _onSystemMessage ( self, payload: dict ) -> None:
		"""
		:param payload: `{ command, data }`
		"""
		if payload.get( "command" ) == INSTANCE_COMMANDS.INSTANCE_LIST:
			self._setInstancesList( payload[ "data" ][ "instancesList" ] )

	def _onModuleMessage ( self, payload: dict ) -> None:
		"""
		:param payload: module payload, ignored if the module is unknown
		"""
		module = self._modulesRegistry.getModule( payload.get( "moduleUUID" ) )
		if module is not None:
			module.input( payload )

	def _setInstancesList ( self, instancesList: list ) -> None:
		"""
		:param instancesList: UUIDs of the instances on the server
		"""
		self._instancesList = instancesList[ : ]
		if self._onInstancesList is not None:
			self._onInstancesList( self.instancesList )

		### the joined instance was removed
		if self._instanceUUID is not None and self._instanceUUID not in instancesList:
			self._setInstance( None )

		### first list after connection: join the preferred instance, or the default one
		if self._joinOnList and self.connected:
			self._joinOnList = False
			if self._preferredInstanceUUID is None:
				return

			instanceUUID = self._preferredInstanceUUID if self._preferredInstanceUUID in instancesList else DEFAULT_INSTANCE_UUID
			if instanceUUID in instancesList:
				self.joinInstance( instanceUUID )

	def _setInstance ( self, instanceUUID: str ) -> None:
		"""
		Sets the joined instance. Leaving one drops its modules here.

		:param instanceUUID: None when none
		"""
		if instanceUUID == self._instanceUUID:
			return

		if self._instanceUUID is not None:
			for UUID in self._modulesRegistry.modulesList:
				self._modulesRegistry.removeModule( UUID )

		self._instanceUUID = instanceUUID
		if self._onInstanceChange is not None:
			self._onInstanceChange( instanceUUID )
