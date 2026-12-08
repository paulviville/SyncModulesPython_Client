"""
Scenarios of the tester: for each module type, a list of synced changes using every command.

Each step is ( name, function( module, registry ) ). The steps are run by each registry in turn.
"""

from SyncModulesPython import ModuleCore, ModulesRegistry, newUUID

MATRIX = [ 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 2, 3, 1 ]
DISPLAY_UUID = newUUID( )
AUDIO = { "name": "a.mp3", "type": "audio/mpeg", "data": "data:audio/mpeg;base64,AAAA", "duration": 10 }


def addObjects ( module: ModuleCore, registry: ModulesRegistry ) -> None:
	"""
	Adds four ObjectModules.
	"""
	for _ in range( 4 ):
		registry.addModule( "ObjectModule", sync=True )


def otherObjects ( module: ModuleCore, registry: ModulesRegistry ) -> list:
	"""
	:return: UUIDs of the ObjectModules other than module
	"""
	return [ other.UUID for other in registry.modules.values( ) if other.type == "ObjectModule" and other is not module ]


def setParts ( module: ModuleCore, registry: ModulesRegistry ) -> None:
	"""
	Gives an ObjectModule to each role of an AvatarModule.
	"""
	module.setParts( dict( zip( module.parts, otherObjects( module, registry ) ) ), True )


SCENARIOS = {
	"ModuleCore": [
		( "setLabel", lambda m, r: m.setLabel( "label é", True ) ),
		( "setLock", lambda m, r: m.setLock( True, True ) ),
	],
	"ScalarModule": [
		( "updateValue", lambda m, r: m.updateValue( 3.5, True ) ),
	],
	"SwitchModule": [
		( "toggle on", lambda m, r: m.toggle( True, True ) ),
		( "toggle off", lambda m, r: m.toggle( False, True ) ),
		( "toggle on again", lambda m, r: m.toggle( True, True ) ),
	],
	"TextModule": [
		( "updateText", lambda m, r: m.updateText( "hello é\n\"world\"", True ) ),
	],
	"Vector3Module": [
		( "updateVector", lambda m, r: m.updateVector( [ 1, 2.5, -3 ], True ) ),
	],
	"TriggerModule": [
		( "trigger", lambda m, r: m.trigger( True ) ),
	],
	"LineModule": [
		( "updateLine", lambda m, r: m.updateLine( { "origin": [ 1, 2, 3 ], "end": [ 4, 5, 6 ] }, True ) ),
		( "updateLine end", lambda m, r: m.updateLine( { "end": [ 7, 8, 9 ] }, True ) ),
	],
	"TextLogModule": [
		( "addText", lambda m, r: m.addText( "cleared", True ) ),
		( "clear", lambda m, r: m.clear( True ) ),
		( "addText first", lambda m, r: m.addText( "first", True ) ),
		( "addText second", lambda m, r: m.addText( "second", True ) ),
		( "addText third", lambda m, r: m.addText( "third", True ) ),
		( "updateText", lambda m, r: m.updateText( { "UUID": m.textLogs[ 0 ][ "UUID" ], "text": "edited" }, True ) ),
		( "removeText", lambda m, r: m.removeText( { "UUID": m.textLogs[ 1 ][ "UUID" ] }, True ) ),
	],
	"PingModule": [
		( "ping", lambda m, r: m.ping( True ) ),
	],
	"TransformModule": [
		( "updateTransform", lambda m, r: m.updateTransform( { "translation": [ 1, 2, 3 ], "rotation": [ 0, 0, 0.6, 0.8 ], "scale": [ 2, 0, 2 ] }, True ) ),
		( "updateTransform translation", lambda m, r: m.updateTransform( { "translation": [ 4, 5, 6 ] }, True ) ),
	],
	"CameraModule": [
		( "updateCamera", lambda m, r: m.updateCamera( { "fov": 60, "aspect": 1.5, "near": 0.5, "far": 100 }, True ) ),
		( "updateCamera fov", lambda m, r: m.updateCamera( { "fov": 70 }, True ) ),
	],
	"DisplaysModule": [
		( "addDisplay", lambda m, r: m.addDisplay( { "UUID": DISPLAY_UUID, "corners": [ [ 0, 0, 0 ], [ 1, 0, 0 ], [ 0, 1, 0 ], [ 1, 1, 0 ] ] }, True ) ),
		( "setMatrices view", lambda m, r: m.setMatrices( { "UUID": DISPLAY_UUID, "view": MATRIX }, True ) ),
		( "setMatrices projection", lambda m, r: m.setMatrices( { "UUID": DISPLAY_UUID, "projection": MATRIX }, True ) ),
	],
	"ObjectModule": [
		( "add objects", addObjects ),
		( "addChildren", lambda m, r: m.addChildren( otherObjects( m, r ), True ) ),
		( "removeChildren", lambda m, r: m.removeChildren( m.children[ : 1 ], True ) ),
		( "move a child", lambda m, r: r.getModule( m.children[ 0 ] ).addChildren( m.children[ 1 : 2 ], True ) ),
	],
	"OPrimitiveModule": [
		( "setPrimitive", lambda m, r: m.setPrimitive( m.primitiveTypes.Cube, True ) ),
		( "setColor", lambda m, r: m.setColor( [ 1, 0, 0.5, 1 ], True ) ),
	],
	"MeshModule": [
		( "setData", lambda m, r: m.setData( { "positions": [ 0, 0, 0, 1, 0, 0, 0, 1, 0 ], "indices": [ 0, 1, 2 ] }, True ) ),
	],
	"ImageModule": [
		( "setImage", lambda m, r: m.setImage( "data:image/png;base64,AAAA", True ) ),
		( "setImage None", lambda m, r: m.setImage( None, True ) ),
		( "setImage 2 MB", lambda m, r: m.setImage( "data:image/png;base64," + "A" * 2000000, True ) ),
	],
	"Image360Module": [
		( "setImage", lambda m, r: m.setImage( "data:image/png;base64,BBBB", True ) ),
	],
	"NoteModule": [
		( "updateText", lambda m, r: m.updateText( "first\nsecond", True ) ),
	],
	"AmbientLightModule": [
		( "setColor", lambda m, r: m.setColor( [ 0.5, 0.25, 1 ], True ) ),
		( "setIntensity", lambda m, r: m.setIntensity( 2, True ) ),
	],
	"DirectionalLightModule": [
		( "setTarget", lambda m, r: m.setTarget( [ 1, 0, 0 ], True ) ),
	],
	"PointLightModule": [
		( "setDistance", lambda m, r: m.setDistance( 10, True ) ),
		( "setDecay", lambda m, r: m.setDecay( 1, True ) ),
	],
	"SpotLightModule": [
		( "setPenumbra", lambda m, r: m.setPenumbra( 0.5, True ) ),
		( "setAngle", lambda m, r: m.setAngle( 0.25, True ) ),
	],
	"AudioModule": [
		( "setData", lambda m, r: m.setData( AUDIO, True ) ),
		( "setVolume", lambda m, r: m.setVolume( 0.5, True ) ),
		( "play", lambda m, r: m.play( True, True ) ),
		( "setLoop while playing", lambda m, r: m.setLoop( True, True ) ),
		( "pause", lambda m, r: m.play( False, True ) ),
		( "stop", lambda m, r: m.stop( True ) ),
		( "play again", lambda m, r: m.play( True, True ) ),
	],
	"PositionalAudioModule": [
		( "setRefDistance", lambda m, r: m.setRefDistance( 2, True ) ),
		( "setMaxDistance", lambda m, r: m.setMaxDistance( 50, True ) ),
		( "setRolloffFactor", lambda m, r: m.setRolloffFactor( 3, True ) ),
		( "setDistanceModel", lambda m, r: m.setDistanceModel( "linear", True ) ),
		( "setDirectionalCone", lambda m, r: m.setDirectionalCone( { "innerAngle": 90, "outerGain": 0.2 }, True ) ),
	],
	"AvatarModule": [
		( "add objects", addObjects ),
		( "setParts", setParts ),
		( "updatePose", lambda m, r: m.updatePose( {
			"head": { "translation": [ 0, 1.6, 0 ], "rotation": [ 0, 0.6, 0, 0.8 ] },
			"left": { "translation": [ -0.3, 1, 0 ], "rotation": [ 0, 0, 0, 1 ] },
			"right": None
		}, True ) ),
		( "setTracked", lambda m, r: m.setTracked( { "right": True }, True ) ),
		( "remove a part", lambda m, r: r.removeModule( m.parts[ "left" ], True ) ),
	],
}
