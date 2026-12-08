from SyncModulesPython import ModuleCore, ModulesRegistry


def createModule ( type: str ) -> tuple:
	"""
	:param type: module type
	:return: module, its registry, and the list receiving the payloads they send
	"""
	outputs = [ ]
	registry = ModulesRegistry( outputs.append )
	return registry.addModule( type ), registry, outputs


def inputCommand ( module: ModuleCore, command: str, data: dict ) -> None:
	"""
	Applies a payload as received from the network.

	:param module: receiver
	:param command: one of the module commands
	:param data: command dependent
	"""
	module.input( { "moduleUUID": module.UUID, "timestamp": 0, "command": command, "data": data } )


def commandsOf ( payloads: list ) -> list:
	"""
	:param payloads: module payloads
	:return: their commands
	"""
	return [ payload[ "command" ] for payload in payloads ]
