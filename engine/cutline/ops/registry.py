"""Operation registry: every user-visible capability is one typed function.

An *op* is a plain Python function with annotated parameters (pydantic
``Annotated[..., Field(description=...)]``) and a JSON-serialisable return
value. The registry derives an argument model and JSON schema from the
signature, so the same op is exposed unchanged through:

* the HTTP API   (``GET /v1/ops``, ``POST /v1/ops/{name}``)
* the MCP server (one tool per op)
* the CLI        (``cutline ops call <name> key=value ...``)
* Python         (``from cutline.ops import call_op``)

Adapters never contain business logic; they only translate transport.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable, get_type_hints

from pydantic import BaseModel, ConfigDict, create_model

GROUPS = ("journeys", "places", "network", "rules", "live", "system")


@dataclass
class Op:
    name: str
    fn: Callable[..., Any]
    group: str
    title: str
    description: str
    args_model: type[BaseModel]
    primary: bool = False  # main use case; surfaced first to agents
    tags: list[str] = field(default_factory=list)

    def call(self, args: dict[str, Any] | None = None) -> Any:
        parsed = self.args_model.model_validate(args or {})
        return self.fn(**{k: getattr(parsed, k) for k in self.args_model.model_fields})

    def schema(self) -> dict:
        s = self.args_model.model_json_schema()
        s.pop("title", None)
        return s

    def describe(self) -> dict:
        return {"name": self.name, "title": self.title, "group": self.group, "primary": self.primary,
                "description": self.description, "input_schema": self.schema()}


OPS: dict[str, Op] = {}


def _args_model(fn: Callable[..., Any]) -> type[BaseModel]:
    hints = get_type_hints(fn, include_extras=True)
    fields: dict[str, Any] = {}
    for name, p in inspect.signature(fn).parameters.items():
        ann = hints.get(name, Any)
        default = ... if p.default is inspect.Parameter.empty else p.default
        fields[name] = (ann, default)
    return create_model(f"{fn.__name__}_args", __config__=ConfigDict(extra="forbid"), **fields)


def op(group: str, *, title: str, primary: bool = False, tags: list[str] | None = None):
    """Register a function as an operation."""
    if group not in GROUPS:
        raise ValueError(group)

    def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
        doc = inspect.getdoc(fn) or ""
        OPS[fn.__name__] = Op(fn.__name__, fn, group, title, doc, _args_model(fn), primary, tags or [])
        return fn

    return deco


def call_op(name: str, args: dict[str, Any] | None = None) -> Any:
    if name not in OPS:
        raise KeyError(f"unknown op '{name}'. Known: {', '.join(sorted(OPS))}")
    return OPS[name].call(args)


def list_ops(group: str | None = None) -> list[Op]:
    ops = [o for o in OPS.values() if group in (None, o.group)]
    return sorted(ops, key=lambda o: (not o.primary, GROUPS.index(o.group), o.name))
