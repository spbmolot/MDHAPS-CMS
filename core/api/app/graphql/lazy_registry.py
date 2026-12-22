"""Namespace module for strawberry LazyType resolution of generated types.

Dynamic content object types can reference each other in cycles (type A has a
relation to type B and B back to A), so relation fields point at the target
through strawberry's LazyType, resolved by attribute name in this module.
build_schema registers every generated type here right before constructing
the strawberry.Schema; resolution happens synchronously inside the schema
constructor (guarded by a threading lock there), so overwriting attributes on
the next registry change can never affect already-built immutable schemas.
"""
