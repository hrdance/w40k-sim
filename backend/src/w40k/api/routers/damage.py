from fastapi import APIRouter, HTTPException

from w40k.api.deps import SessionDep
from w40k.api.schemas import (
    ExpectedDamageRequest,
    ExpectedDamageResponse,
    SimulateRequest,
    SimulateResponse,
)
from w40k.engine.expected import expected_breakdown
from w40k.services.simulation import InvalidRequest, NotFound, simulate

router = APIRouter(prefix="/api")


@router.post("/expected-damage")
def post_expected_damage(req: ExpectedDamageRequest) -> ExpectedDamageResponse:
    """Expected damage from stats you supply directly."""
    b = expected_breakdown(req.weapon.to_engine(), req.target.to_engine())
    return ExpectedDamageResponse(
        expected_damage=b.expected_damage,
        hit_on=b.hit_on,
        wound_on=b.wound_on,
        save_on=b.save_on,
        p_hit=b.p_hit,
        p_wound=b.p_wound,
        p_fail_save=b.p_fail_save,
    )


@router.post("/simulate")
def post_simulate(req: SimulateRequest, session: SessionDep) -> SimulateResponse:
    """Expected damage from database units: chosen weapons against a defender."""
    try:
        return simulate(session, req)
    except NotFound as e:
        raise HTTPException(404, str(e)) from e
    except InvalidRequest as e:
        raise HTTPException(422, str(e)) from e
