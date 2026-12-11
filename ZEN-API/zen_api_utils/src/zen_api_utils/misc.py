#################################################################
# File        : misc.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################


import configparser
import ssl
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from grpclib.client import Channel
from grpclib.config import Configuration
from grpclib.const import Cardinality
from loguru import logger

from zen_api_utils.validation import positive


@dataclass(frozen=True)
class RpcTimeoutPolicy:
    """Opt-in call deadlines in seconds; None means unlimited.

    Streams are unlimited by default. Exact route overrides take precedence,
    including a None override. These limits stop waiting, not hardware.
    """

    read_s: float | None = 60.0
    move_s: float | None = 300.0
    acquisition_s: float | None = None
    overrides: Mapping[str, float | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, value in (("read_s", self.read_s), ("move_s", self.move_s),
                            ("acquisition_s", self.acquisition_s), *self.overrides.items()):
            if value is not None:
                positive(value, name)
        object.__setattr__(self, "overrides", MappingProxyType(dict(self.overrides)))

    def timeout_for(self, route: str, cardinality: Cardinality) -> float | None:
        """Select a deadline without limiting Register or Monitor streams."""
        if route in self.overrides:
            return self.overrides[route]
        if cardinality is not Cardinality.UNARY_UNARY:
            return None
        method = route.rsplit("/", 1)[-1]
        if method in {"RunExperiment", "RunSnap", "StartExperiment", "StartSnap", "StartLive", "StartContinuous"}:
            return self.acquisition_s
        if method in {"MoveTo", "MoveToContainer", "FindSurface", "RecallFocus", "StoreFocus", "LockFocus"}:
            return self.move_s
        return self.read_s


class _PolicyChannel(Channel):
    def __init__(self, *args, timeout_policy: RpcTimeoutPolicy, **kwargs):
        super().__init__(*args, **kwargs)
        self.timeout_policy = timeout_policy

    def request(self, name, cardinality, request_type, reply_type, *, timeout=None, deadline=None, metadata=None):
        if timeout is None and deadline is None:
            timeout = self.timeout_policy.timeout_for(name, cardinality)
        return super().request(name, cardinality, request_type, reply_type,
                               timeout=timeout, deadline=deadline, metadata=metadata)


def set_logging():
    """Return the shared logger without changing application-owned handlers."""

    return logger


def initialize_zenapi(
    config_file: str | Path = "config.ini",
    grpc_config: Configuration | None = None,
    *,
    timeout_policy: RpcTimeoutPolicy | None = None,
) -> tuple[Channel, list[tuple[str, str]]]:
    """
    Create an gRPC channel for ZEN-API using the specified configuration file.

    Args:
        config_file (str | Path): Path to the configuration file. Can be a string or Path object.
                                   If a relative path is provided, it will be resolved relative
                                   to the current working directory. Defaults to "config.ini".
        grpc_config (Configuration | None): Optional grpclib transport configuration.
        timeout_policy: Opt-in default RPC deadlines. Omitted preserves the existing channel behavior.

    Returns:
        Tuple consisting of gRPC Channel and metadata as a list of tuples.

    Raises:
        FileNotFoundError: If the configuration file does not exist.
    """

    # Convert to Path object and resolve to absolute path
    config_path = Path(config_file).resolve()

    # Check if config file exists
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    # get the configuration
    config = configparser.ConfigParser()
    config.read(config_path)

    # Create SSL context
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    # Load a "certification authority" (CA) certificate
    # Resolve cert_file path relative to config file location if it's relative
    cert_file = Path(config["api"]["cert_file"])
    if not cert_file.is_absolute():
        cert_file = (config_path.parent / cert_file).resolve()

    context.load_verify_locations(cafile=str(cert_file))
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True

    # Set protocol which should be used during the SSL/TLS handshake
    context.set_alpn_protocols(["h2"])
    channel_type = Channel if timeout_policy is None else _PolicyChannel
    policy_options = {} if timeout_policy is None else {"timeout_policy": timeout_policy}
    channel = channel_type(
        host=config["api"]["host"],
        port=int(config["api"]["port"]),
        ssl=context,
        config=grpc_config,
        **policy_options,
    )
    metadata = [("control-token", config["api"]["control-token"])]

    return channel, metadata


@asynccontextmanager
async def open_zen_channel(
    config_file: str | Path = "config.ini",
    grpc_config: Configuration | None = None,
    *,
    timeout_policy: RpcTimeoutPolicy | None = None,
) -> AsyncIterator[tuple[Channel, list[tuple[str, str]]]]:
    """Open a channel on the current event loop and always close it.

    No retry or hardware stop is implied by cancellation or a deadline.
    """
    channel, metadata = initialize_zenapi(config_file, grpc_config, timeout_policy=timeout_policy)
    try:
        yield channel, metadata
    finally:
        channel.close()


def path_validator(v: str | Path) -> Path:
    """Returns a Path object.

    Args:
        v: A string or Path object.

    Returns:
        Path: A Path object.

    Raises:
        ValueError: If the value is not a string or Path object.
    """
    if isinstance(v, (str, Path)):
        return Path(v)
    raise ValueError("value is not a valid path")
