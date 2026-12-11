# -*- coding: utf-8 -*-

#################################################################
# File        : objective.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################


# import the auto-generated python modules
from zen_api_utils.compatibility import api_capabilities
from zen_api_utils.validation import integer

with api_capabilities("Objective information"):
    from zen_api.lm.hardware.v2 import (
        ObjectiveChangerServiceGetObjectivesResponse,
        ObjectiveData,
        OptovarData,
        OptovarServiceGetOptovarsResponse,
    )


def get_objective_by_position(
    objectives: ObjectiveChangerServiceGetObjectivesResponse, position: int
) -> ObjectiveData | None:
    """
    Return the objective that matches the given position from the objectives list.
    Args:
        objectives (ObjectiveChangerServiceGetObjectivesResponse):
            An object containing a list of objectives.
        position (int):
            The position of the objective to retrieve.
    Returns:
        ObjectiveData | None:
            The objective at the specified position if found, otherwise None.
    """
    for obj in objectives.objectives:
        if obj.position == position:
            return obj
    return None


def get_optovar_by_position(optovars: OptovarServiceGetOptovarsResponse, position: int) -> OptovarData | None:
    """
    Return the optovar that matches the given position from the objectives list.
    Args:
        objectives (OptovarServiceGetOptovarsResponse):
            An object containing a list of optovars.
        position (int):
            The position of the optovar to retrieve.
    Returns:
        OptovarData | None:
            The optovar at the specified position if found, otherwise None.
    """
    for opt in optovars.optovars:
        if opt.position == position:
            return opt
    return None


def get_used_objective_positions(objectives: ObjectiveChangerServiceGetObjectivesResponse) -> list[int]:
    """
    Generates a list of used objective positions from a collection of objective data.
    Args:
        objectives (ObjectiveChangerServiceGetObjectivesResponse):
            An object containing a list of objectives with their respective positions.
    Returns:
        List[int]:
            A list of all positions currently in use by the objectives.
    """

    used_positions: list[int] = []

    for obj in objectives.objectives:
        used_positions.append(obj.position)

    return used_positions


def require_objective(objectives: ObjectiveChangerServiceGetObjectivesResponse, position: int) -> ObjectiveData:
    """Return a known objective slot or raise before a movement is sent."""
    integer(position, "objective position", minimum=1)
    objective = get_objective_by_position(objectives, position)
    if objective is None:
        raise ValueError(f"Unknown objective slot {position}; available: {get_used_objective_positions(objectives)}")
    return objective


def require_optovar(optovars: OptovarServiceGetOptovarsResponse, position: int) -> OptovarData:
    """Return a known optovar slot or raise before a movement is sent."""
    integer(position, "optovar position", minimum=1)
    optovar = get_optovar_by_position(optovars, position)
    if optovar is None:
        raise ValueError(f"Unknown optovar slot {position}; available: {get_used_optovar_positions(optovars)}")
    return optovar


def is_immersion_objective(objective: ObjectiveData) -> bool:
    """Classify non-AIR, including unspecified immersion, conservatively."""
    with api_capabilities("Objective immersion information"):
        from zen_api.lm.hardware.v2 import ObjectiveChangerImmersionTypes
    return objective.immersion_type != ObjectiveChangerImmersionTypes.AIR


async def get_active_objective(service) -> ObjectiveData:
    """Read the active objective and require a matching inventory slot."""
    with api_capabilities("Objective information", service, methods=("get_objectives", "get_position")):
        from zen_api.lm.hardware.v2 import ObjectiveChangerServiceGetObjectivesRequest, ObjectiveChangerServiceGetPositionRequest
        inventory = await service.get_objectives(ObjectiveChangerServiceGetObjectivesRequest())
        position = await service.get_position(ObjectiveChangerServiceGetPositionRequest())
    return require_objective(inventory, position.value)


async def get_immersion_objective_positions(service) -> list[int]:
    """Read inventory slots with immersion or unspecified immersion types."""
    with api_capabilities("Objective information", service, methods=("get_objectives",)):
        from zen_api.lm.hardware.v2 import ObjectiveChangerServiceGetObjectivesRequest
        inventory = await service.get_objectives(ObjectiveChangerServiceGetObjectivesRequest())
    return sorted(item.position for item in inventory.objectives if is_immersion_objective(item))


async def get_current_objective_and_optovar(objective_service, optovar_service) -> tuple[int, int]:
    """Read objective and optovar positions; requires both changer services."""
    with api_capabilities("Objective/optovar positions"):
        from zen_api.lm.hardware.v2 import ObjectiveChangerServiceGetPositionRequest, OptovarServiceGetPositionRequest
        with api_capabilities("Objective position", objective_service, methods=("get_position",)):
            objective = await objective_service.get_position(ObjectiveChangerServiceGetPositionRequest())
        with api_capabilities("Optovar position", optovar_service, methods=("get_position",)):
            optovar = await optovar_service.get_position(OptovarServiceGetPositionRequest())
    return objective.value, optovar.value


async def get_current_objective_and_optovar_names(objective_service, optovar_service) -> tuple[tuple[str, int], tuple[str, int]]:
    """Read inventories and return ((objective name, slot), (optovar name, slot))."""
    with api_capabilities("Objective/optovar information"):
        from zen_api.lm.hardware.v2 import ObjectiveChangerServiceGetObjectivesRequest, OptovarServiceGetOptovarsRequest
        with api_capabilities("Objective inventory", objective_service, methods=("get_objectives",)):
            objectives = await objective_service.get_objectives(ObjectiveChangerServiceGetObjectivesRequest())
        with api_capabilities("Optovar inventory", optovar_service, methods=("get_optovars",)):
            optovars = await optovar_service.get_optovars(OptovarServiceGetOptovarsRequest())
    obj_position, opt_position = await get_current_objective_and_optovar(objective_service, optovar_service)
    obj, opt = require_objective(objectives, obj_position), require_optovar(optovars, opt_position)
    return (obj.name, obj.position), (opt.name, opt.position)


def get_used_optovar_positions(optovars: OptovarServiceGetOptovarsResponse) -> list[int]:
    """
    Generates a list of used optovar positions from a collection of optovar data.
    Args:
        objectives (OptovarServiceGetOptovarsResponse):
            An object containing a list of optovars with their respective positions.
    Returns:
        List[int]:
            A list of all positions currently in use by the optovars.
    """

    used_positions: list[int] = []

    for opt in optovars.optovars:
        used_positions.append(opt.position)

    return used_positions
