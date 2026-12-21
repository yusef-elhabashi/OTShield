"""Pydantic domain models with input validation.

All asset properties are SIMULATED. Logical IP addresses are labels inside the
virtual lab; they are not configured on any real network interface.
"""
from __future__ import annotations

import ipaddress
import re
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

ANY = "ANY"
UNKNOWN = "UNKNOWN"

_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-_]{1,39}$")
PROTOCOLS = ("TCP", ANY)


class Action(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"


def _check_id(v: str) -> str:
    v = v.strip().upper()
    if not _ID_RE.match(v):
        raise ValueError("ID must be 2-40 chars: A-Z, 0-9, '-' or '_'")
    return v


class Zone(BaseModel):
    zone_id: str
    name: str = Field(min_length=2, max_length=80)
    zone_type: str = Field(description="enterprise | dmz | supervisory | control | engineering | other")
    purdue_level: str = ""
    security_level_target: int = Field(default=1, ge=0, le=4, description="Design target SL-T (reference only)")
    description: str = ""
    color: str = "#4b8bbe"

    chk_id = field_validator("zone_id")(lambda cls, v: _check_id(v))

    @field_validator("zone_type")
    @classmethod
    def _zt(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("enterprise", "dmz", "supervisory", "control", "engineering", "other"):
            raise ValueError("invalid zone_type")
        return v


class ServiceDef(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    protocol: str = "TCP"
    logical_port: int = Field(ge=1, le=65535)
    description: str = ""

    @field_validator("protocol")
    @classmethod
    def _p(cls, v: str) -> str:
        v = v.upper()
        if v != "TCP":
            raise ValueError("Only TCP services are simulated")
        return v


class Asset(BaseModel):
    asset_id: str
    name: str = Field(min_length=2, max_length=80)
    device_type: str = Field(min_length=2, max_length=60)
    zone_id: str
    logical_ip: str
    loopback_alias: str = ""
    security_role: str = ""
    trust_classification: str = "trusted"
    services: List[ServiceDef] = Field(default_factory=list)
    description: str = ""
    status: str = "active"
    simulated: bool = True

    chk_id = field_validator("asset_id")(lambda cls, v: _check_id(v))
    chk_zone = field_validator("zone_id")(lambda cls, v: _check_id(v))

    @field_validator("logical_ip")
    @classmethod
    def _ip(cls, v: str) -> str:
        ipaddress.IPv4Address(v.strip())
        return v.strip()

    @field_validator("loopback_alias")
    @classmethod
    def _alias(cls, v: str) -> str:
        if not v:
            return v
        ip = ipaddress.IPv4Address(v.strip())
        if not ip.is_loopback:
            raise ValueError("loopback_alias must be inside 127.0.0.0/8 (lab is loopback-only)")
        return str(ip)

    @field_validator("trust_classification")
    @classmethod
    def _trust(cls, v: str) -> str:
        v = v.lower()
        if v not in ("trusted", "restricted", "critical", "untrusted"):
            raise ValueError("invalid trust classification")
        return v


class Conduit(BaseModel):
    conduit_id: str
    name: str = Field(min_length=2, max_length=80)
    source_zone: str
    dest_zone: str
    direction: str = "unidirectional"
    permitted_services: List[str] = Field(default_factory=list, description="e.g. ['TCP/502']")
    description: str = ""

    chk_id = field_validator("conduit_id")(lambda cls, v: _check_id(v))

    @field_validator("direction")
    @classmethod
    def _dir(cls, v: str) -> str:
        if v not in ("unidirectional", "bidirectional"):
            raise ValueError("direction must be unidirectional or bidirectional")
        return v

    @field_validator("permitted_services")
    @classmethod
    def _svc(cls, v: List[str]) -> List[str]:
        out = []
        for s in v:
            s = s.strip().upper()
            m = re.match(r"^TCP/(\d{1,5})$", s)
            if not m or not (1 <= int(m.group(1)) <= 65535):
                raise ValueError(f"invalid service '{s}', expected TCP/<port>")
            out.append(s)
        return out

    @model_validator(mode="after")
    def _zones(self):
        if self.source_zone == self.dest_zone:
            raise ValueError("a conduit connects two different zones")
        return self


class Policy(BaseModel):
    policy_id: str
    name: str = Field(min_length=2, max_length=100)
    source_zone: str = ANY
    source_asset: str = ANY
    dest_zone: str = ANY
    dest_asset: str = ANY
    protocol: str = "TCP"
    dest_port: str = ANY  # numeric string or ANY
    action: Action
    priority: int = Field(default=100, ge=1, le=10000)
    enabled: bool = True
    justification: str = ""
    owner: str = "OT Security Team"
    created_at: Optional[str] = None
    modified_at: Optional[str] = None

    chk_id = field_validator("policy_id")(lambda cls, v: _check_id(v))

    @field_validator("source_zone", "source_asset", "dest_zone", "dest_asset")
    @classmethod
    def _sel(cls, v: str) -> str:
        v = (v or ANY).strip().upper()
        if v in (ANY, UNKNOWN):
            return v
        return _check_id(v)

    @field_validator("protocol")
    @classmethod
    def _proto(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in PROTOCOLS:
            raise ValueError("protocol must be TCP or ANY")
        return v

    @field_validator("dest_port")
    @classmethod
    def _port(cls, v) -> str:
        v = str(v).strip().upper()
        if v == ANY:
            return v
        if not v.isdigit() or not (1 <= int(v) <= 65535):
            raise ValueError("dest_port must be 1-65535 or ANY")
        return str(int(v))


class ConnectionRequest(BaseModel):
    """What the gateway evaluates. Source/dest are resolved inventory facts."""
    request_id: str
    source_asset: str  # asset id or UNKNOWN
    source_zone: str  # zone id or UNKNOWN
    dest_asset: str
    dest_zone: str
    protocol: str = "TCP"
    dest_port: int


class TraceStep(BaseModel):
    policy_id: str
    priority: int
    action: str
    outcome: str  # SKIPPED_DISABLED | NO_MATCH | MATCH | NOT_REACHED
    reason: str


class Decision(BaseModel):
    action: Action
    matched_policy: Optional[str]  # None => default action
    is_default: bool
    reason: str
    trace: List[TraceStep] = Field(default_factory=list)


class Scenario(BaseModel):
    scenario_id: str
    name: str
    description: str
    source_asset: str  # may be UNKNOWN-xxx for an unregistered identity
    dest_asset: str
    dest_port: int
    protocol: str = "TCP"
    expected_action: Action
    expected_reach: bool
    category: str = "baseline"
    explanation: str = ""
