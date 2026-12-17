"""
Scenarios of the tester: for each module type, a list of synced changes using every command.

Each step is ( name, function( module, registry ) ). The steps are run by each registry in turn.
"""

from SyncModulesPython import ModuleCore, ModulesRegistry, newUUID

MATRIX = [ 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 2, 3, 1 ]
CAMERA_UUID = newUUID( )
NODE_UUIDS = [ newUUID( ), newUUID( ) ]
AUDIO = { "name": "a.mp3", "type": "audio/mpeg", "data": "data:audio/mpeg;base64,AAAA", "duration": 10 }


POINTS = [
	( "addPoints", lambda m, r: m.addPoints( [ { "UUID": "p0", "position": [ 1, 2, 3 ] }, { "UUID": "p1", "position": [ 4, 5, 6 ] } ], True ) ),
	( "updatePoints", lambda m, r: m.updatePoints( [ { "UUID": "p0", "position": [ 7, 8, 9 ] } ], True ) ),
	( "removePoints", lambda m, r: m.removePoints( [ { "UUID": "p1" } ], True ) ),
	( "clear", lambda m, r: m.clear( True ) ),
	( "addPoints again", lambda m, r: m.addPoints( [ { "UUID": "p2", "position": [ 0, 1, 0 ] } ], True ) ),
]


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
		( "addTag a", lambda m, r: m.addTag( "a", True ) ),
		( "addTag b", lambda m, r: m.addTag( "b", True ) ),
		( "removeTag a", lambda m, r: m.removeTag( "a", True ) ),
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
		( "add camera", lambda m, r: r.addModule( "OCameraModule", CAMERA_UUID, True ) ),
		( "setId", lambda m, r: m.setId( "wall", True ) ),
		( "setGeometries", lambda m, r: m.setGeometries( [ { "label": "left", "corners": [ [ 0, 0, 0 ], [ 1, 0, 0 ], [ 0, 1, 0 ], [ 1, 1, 0 ] ] } ], True ) ),
		( "setEye", lambda m, r: m.setEye( [ 0.5, 0.5, 2 ], True ) ),
		( "attachCamera", lambda m, r: m.attachCamera( 0, CAMERA_UUID, True ) ),
		( "computeMatrices", lambda m, r: m.computeMatrices( True ) ),
		( "detachCamera", lambda m, r: m.detachCamera( 0, True ) ),
	],
	"OCameraModule": [
		( "updateCamera", lambda m, r: m.updateCamera( { "fov": 60, "near": 0.5, "far": 100 }, True ) ),
		( "updateMatrix view", lambda m, r: m.updateMatrix( { "view": MATRIX }, True ) ),
		( "updateMatrix projection", lambda m, r: m.updateMatrix( { "projection": MATRIX }, True ) ),
	],
	"PrimitiveModule": [
		( "updatePrimitive", lambda m, r: m.updatePrimitive( m.primitiveTypes.Cube, True ) ),
		( "updateColor", lambda m, r: m.updateColor( [ 1, 0, 0.5, 1 ], True ) ),
	],
	"FileModule": [
		( "updateFile", lambda m, r: m.updateFile( { "name": "a.txt", "type": "text/plain", "data": "data:text/plain;base64,AAAA" }, True ) ),
	],
	"SkeletonModule": [
		( "setBones", lambda m, r: m.setBones( [ { "UUID": "root" }, { "UUID": "arm", "parent": "root" } ], True ) ),
		( "setTransforms", lambda m, r: m.setTransforms( [ { "UUID": "arm", "transform": { "translation": [ 0, 1, 0 ] } } ], True ) ),
	],
	"PointsModule": POINTS,
	"BezierCurveModule": POINTS,
	### legacy late join defects, as in JS: SET_STATE only adds points ( removed grid points come back ),
	### and SET_NODES resets the node locks: the scenarios avoid them
	"BezierPatchModule": [
		( "updatePoints", lambda m, r: m.updatePoints( [ { "UUID": 5, "position": [ 0, 0, 1 ] } ], True ) ),
		*POINTS[ :1 ],
	],
	"GLTFModule": [
		( "updateFile", lambda m, r: m.updateFile( { "name": "a.glb", "type": "model/gltf-binary", "data": "data:model/gltf-binary;base64,AAAA" }, True ) ),
		( "setNodes", lambda m, r: m.setNodes( [ { "UUID": NODE_UUIDS[ 0 ], "children": NODE_UUIDS[ 1 : ] }, { "UUID": NODE_UUIDS[ 1 ] } ], True ) ),
		( "updateNodes", lambda m, r: m.updateNodes( [ { "UUID": NODE_UUIDS[ 1 ], "transform": { "translation": [ 1, 2, 3 ] } } ], True ) ),
		( "setNodesMap", lambda m, r: m.setNodesMap( [ { "nodeId": 0, "nodeUUID": NODE_UUIDS[ 0 ] }, { "nodeId": 1, "nodeUUID": NODE_UUIDS[ 1 ] } ], True ) ),
		( "setLock", lambda m, r: m.setLock( True, True ) ),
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
	"BooleanModule": [
		( "setValue", lambda m, r: m.setValue( True, True ) ),
	],
	"ColorModule": [
		( "setColor", lambda m, r: m.setColor( [ 1, 0, 0.5, 1 ], True ) ),
	],
	"MenuModule": [
		( "attachModules", lambda m, r: m.attachModules( NODE_UUIDS, True ) ),
		( "detachModules", lambda m, r: m.detachModules( NODE_UUIDS[ : 1 ], True ) ),
	],
	"ToggleModule": [
		( "setValue", lambda m, r: m.setValue( True, True ) ),
	],
	"ButtonModule": [
		( "trigger", lambda m, r: m.trigger( True ) ),
	],
	"TextInputModule": [
		( "updateText", lambda m, r: m.updateText( "input", True ) ),
	],
	"LabelModule": [
		( "updateText", lambda m, r: m.updateText( "label", True ) ),
	],
	"ColorPickerModule": [
		( "setColor", lambda m, r: m.setColor( [ 0, 1, 0, 1 ], True ) ),
	],
	"SliderModule": [
		( "setRange", lambda m, r: m.setRange( { "min": -1, "max": 10, "step": 0.5 }, True ) ),
		( "updateValue", lambda m, r: m.updateValue( 4.5, True ) ),
	],
	"SelectorModule": [
		( "addText", lambda m, r: m.addText( "first", True ) ),
		( "select", lambda m, r: m.select( m.getState( )[ "textLogs" ][ 0 ][ "UUID" ], True ) ),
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
