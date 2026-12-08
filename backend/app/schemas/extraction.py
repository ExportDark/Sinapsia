"""Schemas of the extraction task (DECISIONS §5-§6). Everything the LLM returns is validated here.

Attributes go as a list of key/value pairs instead of a free dict: the structured-output schema of the API
handles a fixed shape better than arbitrary keys. The engine turns them into `nodes.attributes`."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class NodeType(str, Enum):
    RULE = "RULE"
    CONDITION = "CONDITION"
    PROCESS = "PROCESS"
    ENTITY = "ENTITY"
    EXCEPTION = "EXCEPTION"


class RelationType(str, Enum):
    REQUIRES = "REQUIRES"
    CONSTRAINS = "CONSTRAINS"
    TRIGGERS = "TRIGGERS"
    EXCEPTION_TO = "EXCEPTION_TO"
    INVOLVES = "INVOLVES"
    PART_OF = "PART_OF"
    PRECEDES = "PRECEDES"


class Attribute(BaseModel):
    key: str
    value: str


class ExtractedElement(BaseModel):
    id: str  # local to the fragment ("E1"); relations point to it
    type: NodeType
    name: str
    description: str = ""
    attributes: list[Attribute] = []
    quote: str  # verbatim text of the fragment that supports the element


class ExtractedRelation(BaseModel):
    source: str  # element id of the same fragment
    target: str
    type: RelationType
    explanation: str = ""
    quote: str  # the confidence is computed by the engine from the evidence, never asked of the model


class FragmentExtraction(BaseModel):
    fragment: int  # number of the fragment inside the prompt (1..N)
    elements: list[ExtractedElement] = []
    relations: list[ExtractedRelation] = []


class ExtractionResponse(BaseModel):
    fragments: list[FragmentExtraction]
