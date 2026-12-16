# SyncModules - Python client

Tester for [SyncModulesPython](https://github.com/paulviville/SyncModulesPython), and the network classes to connect Python applications to SyncModules_Server.

Python 3.10 or later. `websockets` is only needed to connect to a server:

```
git submodule update --init
python -m pip install -r requirements.txt
```

## Tester

```
python main.py                     in memory, no server needed
python main.py --live              through a server running on localhost:3000
python main.py --live --url ws://host --port 3000 --filter Audio
```

For each module type, several registries run in this one client. Three of them share an instance and make the changes of `Tester/scenarios.py` in turn, then a fourth one joins late:

- **sync**: every change reaches the other registries, in order. They end with the same modules and states, and send nothing back.
- **late join**: the last registry gets the same modules and states.
- **removal**: the module is removed everywhere.

In memory, `LocalPeers` does the work of the server. With `--live`, each registry has its own connection, in a new instance that is removed at the end.

A new module type needs a scenario using all its commands, the tester fails otherwise.

## Tests

`python -m unittest` runs the tests of the behaviour of each module, of the Protocol fixtures ( `tests/fixtures/modules`, `tests/fixtures/malformed.json`, copied from `Protocol/fixtures`: copy them again after a re-export ) and of the client. The client ones are skipped without a server on localhost:3000 ( or the port in `SYNCMODULES_PORT` ). The server must run the same SyncModules version as the library.

## Harness

`harness.py` runs the library behind the JS tester protocol ( `Protocol/SPEC.md` §8 ): JSON lines on stdin / stdout. From `JS/SyncModules_Tester`, with a JS server on a free port:

```
node index.js --modules --client --live url=ws://localhost:3004 -- <python with websockets> ../../Python/SyncModulesPython_Client/harness.py
```

## Network

| File | Role |
|---|---|
| `ClientNetwork.py` | WebSocket connection, in background threads |
| `ClientManager.py` | a `ModulesRegistry` and the instance it is shared in: join, leave, add, remove, clear |

Received messages are applied by `update( )`, in the thread calling it. Call it from the loop of the application:

```python
client = ClientManager( ) ### joins the default instance once connected
client.connect( "ws://localhost", 3000 )

while running:
	client.update( )
	...

client.disconnect( 3 ) ### waits for the last messages to be sent, 3 seconds at most
```

In Blender, use a timer: the Blender API can only be used from its main thread.

```python
def update ( ):
	client.update( )
	return 1 / 60

bpy.app.timers.register( update )
```
