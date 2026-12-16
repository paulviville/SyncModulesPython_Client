import copy
import json
import pathlib
import re
import unittest

from SyncModulesPython import ModulesRegistry, toJSON
from SyncModulesPython.Core import utils

FIXTURES = pathlib.Path( __file__ ).parent / "fixtures"
MODULES = { path.stem: json.loads( path.read_text( encoding="utf-8" ) ) for path in sorted( ( FIXTURES / "modules" ).glob( "*.json" ) ) }
MALFORMED = json.loads( ( FIXTURES / "malformed.json" ).read_text( encoding="utf-8" ) )

UUID_PATTERN = re.compile( r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}" )
TOKEN_PATTERN = re.compile( r"<uuid:(\d+)>" )


def tokenUUID ( n: int ) -> str:
	"""
	:param n: token number
	:return: UUID standing for a token that only exists in the fixtures ( Protocol/SPEC.md §8 )
	"""
	return f"ffffffff-0000-4000-8000-{ n:012d}"


class Tokens:
	"""
	UUID <-> `<uuid:n>` map of one fixture run ( Protocol/SPEC.md §2 ).
	"""

	def __init__ ( self ):
		self._tokens = { } ### UUID -> token

	def normalize ( self, value ):
		"""
		:param value: JSON value
		:return: copy, random UUIDs replaced by tokens, numbered in order of appearance
		"""
		if isinstance( value, str ) and UUID_PATTERN.fullmatch( value ) and not value.startswith( "00000000-0000-" ):
			return self._tokens.setdefault( value, f"<uuid:{ len( self._tokens ) }>" )
		if isinstance( value, list ):
			return [ self.normalize( item ) for item in value ]
		if isinstance( value, dict ):
			return { key: self.normalize( item ) for key, item in value.items( ) }
		return value

	def resolve ( self, value ):
		"""
		:param value: JSON value from a fixture
		:return: copy, tokens replaced by the UUIDs they stand for ( tokenUUID if never seen )
		"""
		if isinstance( value, str ):
			match = TOKEN_PATTERN.fullmatch( value )
			if match is None:
				return value
			for UUID, token in self._tokens.items( ):
				if token == value:
					return UUID
			UUID = tokenUUID( int( match.group( 1 ) ) )
			self._tokens[ UUID ] = value
			return UUID
		if isinstance( value, list ):
			return [ self.resolve( item ) for item in value ]
		if isinstance( value, dict ):
			return { key: self.resolve( item ) for key, item in value.items( ) }
		return value


def comparable ( value ):
	"""
	:param value: JSON value
	:return: copy where `tags` arrays are sorted: they compare as sets
	"""
	if isinstance( value, list ):
		return [ comparable( item ) for item in value ]
	if isinstance( value, dict ):
		return {
			key: sorted( item, key=json.dumps ) if key == "tags" and isinstance( item, list ) else comparable( item )
			for key, item in value.items( )
		}
	return value


def payloadsOf ( outputs: list ) -> list:
	"""
	:param outputs: payloads sent
	:return: plain JSON copies without timestamp ( never compared )
	"""
	payloads = json.loads( toJSON( outputs ) )
	for payload in payloads:
		payload.pop( "timestamp", None )
	return payloads


class WireTest ( unittest.TestCase ):
	"""
	Wire compatibility with the JS reference, from the Protocol fixtures ( Protocol/SPEC.md §3, §4 ).
	fixtures/modules and fixtures/malformed.json are copies of Protocol/fixtures: copy them again
	after a re-export. The JS tester runs the same fixtures through harness.py.
	"""

	def tearDown ( self ):
		utils.setClock( None )

	def createRegistry ( self, fixture: dict, outputs: list ) -> ModulesRegistry:
		"""
		:param fixture: module fixture
		:param outputs: receives the payloads
		:return: registry with the fixture extra modules, added locally
		"""
		registry = ModulesRegistry( outputs.append )
		for extra in fixture[ "extraModules" ]:
			registry.addModule( extra[ "type" ], extra[ "UUID" ] )
		return registry

	def assertPayloads ( self, outputs: list, expected: list, tokens: Tokens ) -> None:
		self.assertEqual( comparable( tokens.normalize( payloadsOf( outputs ) ) ), comparable( expected ) )

	def testSender ( self ):
		for name, fixture in MODULES.items( ):
			with self.subTest( name ):
				outputs = [ ]
				tokens = Tokens( )
				registry = self.createRegistry( fixture, outputs )

				registry.addModule( fixture[ "type" ], fixture[ "moduleUUID" ], True )
				self.assertPayloads( outputs, fixture[ "add" ][ "payloads" ], tokens )
				module = registry.getModule( fixture[ "moduleUUID" ] )

				for step in fixture[ "steps" ]:
					outputs.clear( )
					now = step.get( "now" )
					utils.setClock( ( lambda: now ) if now is not None else None )
					getattr( module, step[ "call" ] )( *tokens.resolve( step[ "args" ] ) )
					utils.setClock( None )

					self.assertPayloads( outputs, step[ "payloads" ], tokens )
					self.assertEqual( comparable( tokens.normalize( json.loads( toJSON( module.getState( ) ) ) ) ), comparable( step[ "state" ] ), step[ "name" ] )

				outputs.clear( )
				outputs.append( module.outputState( ) )
				self.assertPayloads( outputs, fixture[ "state" ][ "payloads" ], tokens )

				outputs.clear( )
				registry.removeModule( fixture[ "moduleUUID" ], True )
				self.assertPayloads( outputs, fixture[ "remove" ][ "payloads" ], tokens )

	def testReceiver ( self ):
		for name, fixture in MODULES.items( ):
			for title, payloads, expected in (
				( "receiver", [ *fixture[ "add" ][ "payloads" ], *( payload for step in fixture[ "steps" ] for payload in step[ "payloads" ] ) ], fixture[ "receiver" ] ),
				( "late join", [ *fixture[ "add" ][ "payloads" ], *fixture[ "state" ][ "payloads" ] ], fixture[ "lateJoin" ] )
			):
				with self.subTest( f"{ name } { title }" ):
					outputs = [ ]
					tokens = Tokens( )
					registry = self.createRegistry( fixture, outputs )
					utils.setClock( lambda: fixture[ "receiverNow" ] )

					for payload in tokens.resolve( copy.deepcopy( payloads ) ):
						module = registry.getModule( payload[ "moduleUUID" ] )
						if module is not None:
							module.input( payload )

					state = registry.getModule( fixture[ "moduleUUID" ] ).getState( )
					self.assertEqual( comparable( tokens.normalize( json.loads( toJSON( state ) ) ) ), comparable( expected[ "state" ] ) )
					self.assertPayloads( outputs, expected[ "sends" ], tokens )

	def testMalformed ( self ):
		setup = MALFORMED[ "setup" ][ "modules" ]
		for case in MALFORMED[ "cases" ]:
			with self.subTest( case[ "name" ] ):
				outputs = [ ]
				registry = ModulesRegistry( outputs.append )
				for module in setup:
					registry.addModule( module[ "type" ], module[ "UUID" ] )

				payload = copy.deepcopy( case[ "payload" ] )
				threw = False
				try:
					module = registry.getModule( payload.get( "moduleUUID" ) )
					if module is not None:
						module.input( payload )
				except Exception:
					threw = True

				self.assertEqual( threw, case[ "threw" ] )
				self.assertEqual( len( outputs ), case[ "sends" ] )
				self.assertEqual( len( registry.getState( ).get( "modulesData" ) or [ ] ), case[ "modules" ] )
				self.assertEqual( comparable( json.loads( toJSON( registry.getModule( setup[ 0 ][ "UUID" ] ).getState( ) ) ) ), comparable( case[ "state" ] ) )
