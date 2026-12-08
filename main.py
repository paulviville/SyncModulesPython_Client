"""
Tests SyncModulesPython with several registries in one client, see README.md.
"""

import argparse
import sys

from Tester.LocalPeers import LocalPeers
from Tester.ModulesTester import ModulesTester


def main ( ) -> int:
	"""
	:return: exit code, 0 if every type passed
	"""
	parser = argparse.ArgumentParser( description=__doc__ )
	parser.add_argument( "--live", action="store_true", help="through a running SyncModules_Server, in memory otherwise" )
	parser.add_argument( "--url", default="ws://localhost", help="server address, without port" )
	parser.add_argument( "--port", type=int, default=3000 )
	parser.add_argument( "--filter", default="", help="only the types containing this text" )
	args = parser.parse_args( )

	createPeers = LocalPeers
	if args.live:
		### imported here: needs websockets, the local mode does not
		from Tester.LivePeers import LivePeers
		createPeers = lambda: LivePeers( args.url, args.port )

	try:
		return 0 if ModulesTester( createPeers ).run( args.filter ) else 1
	except ConnectionError as error:
		print( error )
		return 1


if __name__ == "__main__":
	sys.exit( main( ) )
