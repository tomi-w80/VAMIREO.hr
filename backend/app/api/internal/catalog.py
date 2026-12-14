"""Katalog: Standorte, arbeitsmedizinische Dienste, Tätigkeitsprofile und Maßnahmen (§3.2, §3.3, §7)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.db.session import get_db
from app.models import (
    ActivityProfile,
    EmployeeProfile,
    Location,
    Measure,
    ProfileMeasure,
    Provider,
    ProviderMember,
    User,
)
from app.schemas.health import (
    ImpactOut,
    LocationIn,
    LocationOut,
    MeasureIn,
    MeasureOut,
    MeasureStatusIn,
    ProfileIn,
    ProfileMeasureIn,
    ProfileMeasureOut,
    ProfileOut,
    ProviderIn,
    ProviderMemberIn,
    ProviderMemberOut,
    ProviderOut,
    ReleaseIn,
    SyncOut,
)
from app.services import audit
from app.services import catalog as svc

router = APIRouter(prefix="/catalog", tags=["Katalog"])
_read = require_system("catalog.read")
_manage = require_system("catalog.manage")


def _get(db: Session, model, obj_id: uuid.UUID):  # noqa: ANN001, ANN202
    obj = db.get(model, obj_id)
    if obj is None:
        raise not_found()
    return obj


# --- Standorte ---


@router.get("/locations", response_model=list[LocationOut])
def locations(_: Principal = Depends(_read), db: Session = Depends(get_db)) -> list[Location]:
    return list(db.execute(select(Location).order_by(Location.name)).scalars())


@router.post("/locations", response_model=LocationOut, status_code=201)
def create_location(body: LocationIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)) -> Location:
    loc = svc.save_location(db, p.actor, None, body.model_dump())
    db.commit()
    return loc


@router.put("/locations/{loc_id}", response_model=LocationOut)
def update_location(
    loc_id: uuid.UUID, body: LocationIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Location:
    loc = svc.save_location(db, p.actor, _get(db, Location, loc_id), body.model_dump())
    db.commit()
    return loc


# --- Dienste ---


def _provider_out(db: Session, prov: Provider) -> ProviderOut:
    out = ProviderOut.model_validate(prov)
    rows = db.execute(
        select(ProviderMember, User)
        .join(User, User.id == ProviderMember.user_id)
        .where(ProviderMember.provider_id == prov.id)
    ).all()
    out.members = [
        ProviderMemberOut(id=m.id, user_id=u.id, user_name=u.display_name, valid_until=m.valid_until) for m, u in rows
    ]
    return out


@router.get("/providers", response_model=list[ProviderOut])
def providers(_: Principal = Depends(_read), db: Session = Depends(get_db)) -> list[ProviderOut]:
    return [_provider_out(db, p) for p in db.execute(select(Provider).order_by(Provider.name)).scalars()]


@router.post("/providers", response_model=ProviderOut, status_code=201)
def create_provider(body: ProviderIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ProviderOut:
    prov = svc.save_provider(db, p.actor, None, body.model_dump())
    db.commit()
    return _provider_out(db, prov)


@router.put("/providers/{prov_id}", response_model=ProviderOut)
def update_provider(
    prov_id: uuid.UUID, body: ProviderIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProviderOut:
    prov = svc.save_provider(db, p.actor, _get(db, Provider, prov_id), body.model_dump())
    db.commit()
    return _provider_out(db, prov)


@router.post("/providers/{prov_id}/members", response_model=ProviderOut)
def add_member(
    prov_id: uuid.UUID, body: ProviderMemberIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProviderOut:
    """Persönliches Betriebsarzt-Konto einem Dienst zuordnen (Ende der Beauftragung als Datum)."""
    prov = _get(db, Provider, prov_id)
    user = _get(db, User, body.user_id)
    if not user.is_active:
        raise bad_request("Das Konto ist gesperrt.")
    member = db.execute(
        select(ProviderMember).where(ProviderMember.provider_id == prov.id, ProviderMember.user_id == user.id)
    ).scalar_one_or_none()
    if member is None:
        member = ProviderMember(id=uuid.uuid4(), provider_id=prov.id, user_id=user.id)
        db.add(member)
    member.valid_until = body.valid_until
    audit.record(
        db,
        "provider.member_set",
        p.actor,
        object_type="provider",
        object_id=prov.id,
        details={"user_id": str(user.id), "valid_until": str(body.valid_until)},
    )
    db.commit()
    return _provider_out(db, prov)


@router.delete("/providers/{prov_id}/members/{member_id}", response_model=ProviderOut)
def remove_member(
    prov_id: uuid.UUID, member_id: uuid.UUID, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProviderOut:
    member = db.get(ProviderMember, member_id)
    if member is None or member.provider_id != prov_id:
        raise not_found()
    db.delete(member)
    audit.record(
        db,
        "provider.member_removed",
        p.actor,
        object_type="provider",
        object_id=prov_id,
        details={"user_id": str(member.user_id)},
    )
    db.commit()
    return _provider_out(db, _get(db, Provider, prov_id))


@router.get("/physician-accounts", response_model=list[ProviderMemberOut])
def physician_accounts(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[ProviderMemberOut]:
    """Aktive Konten zur Auswahl (nur Name) – die Rolle „Betriebsarzt“ vergibt die Administration."""
    rows = db.execute(select(User).where(User.is_active.is_(True)).order_by(User.last_name, User.first_name)).scalars()
    return [ProviderMemberOut(id=u.id, user_id=u.id, user_name=u.display_name, valid_until=None) for u in rows]


# --- Maßnahmen ---


def _measure_out(db: Session, m: Measure) -> MeasureOut:
    out = MeasureOut.model_validate(m)
    out.profile_names = sorted(p.name for p in svc.profiles_using(db, m.id))
    return out


@router.get("/measures", response_model=list[MeasureOut])
def measures(_: Principal = Depends(_read), db: Session = Depends(get_db)) -> list[MeasureOut]:
    return [_measure_out(db, m) for m in db.execute(select(Measure).order_by(Measure.code)).scalars()]


@router.post("/measures", response_model=MeasureOut, status_code=201)
def create_measure(body: MeasureIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)) -> MeasureOut:
    m = svc.save_measure(db, p.actor, None, body.model_dump())
    db.commit()
    return _measure_out(db, m)


@router.put("/measures/{measure_id}", response_model=MeasureOut)
def update_measure(
    measure_id: uuid.UUID,
    body: MeasureIn,
    version: int,
    p: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> MeasureOut:
    m = _get(db, Measure, measure_id)
    if m.version != version:
        raise conflict()
    m = svc.save_measure(db, p.actor, m, body.model_dump())
    db.commit()
    return _measure_out(db, m)


@router.get("/measures/{measure_id}/impact", response_model=ImpactOut)
def measure_impact(measure_id: uuid.UUID, _: Principal = Depends(_read), db: Session = Depends(get_db)) -> dict:
    """Betroffene Beschäftigte vor Aktivierung (§3.3)."""
    return svc.impact_measure(db, _get(db, Measure, measure_id))


@router.post("/measures/{measure_id}/status", response_model=SyncOut)
def measure_status(
    measure_id: uuid.UUID, body: MeasureStatusIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> dict:
    result = svc.set_measure_status(db, p.actor, _get(db, Measure, measure_id), body.status)
    db.commit()
    return result


# --- Tätigkeitsprofile ---


def _profile_out(db: Session, prof: ActivityProfile) -> ProfileOut:
    base = {f: getattr(prof, f) for f in ProfileOut.model_fields if f not in ("measures", "employee_count")}
    out = ProfileOut.model_validate(base)
    out.measures = sorted(
        (
            ProfileMeasureOut(
                measure_id=pm.measure_id,
                code=pm.measure.code,
                title=pm.measure.title,
                type=pm.measure.type,
                type_override=pm.type_override,
                second_months=pm.measure.second_months,
                repeat_months=pm.measure.repeat_months,
                second_months_override=pm.second_months_override,
                repeat_months_override=pm.repeat_months_override,
                measure_status=pm.measure.status,
            )
            for pm in prof.measures
        ),
        key=lambda x: x.code,
    )
    out.employee_count = db.execute(
        select(func.count(func.distinct(EmployeeProfile.employee_id))).where(
            EmployeeProfile.profile_id == prof.id, EmployeeProfile.valid_until.is_(None)
        )
    ).scalar_one()
    return out


def _profile(db: Session, prof_id: uuid.UUID) -> ActivityProfile:
    prof = db.execute(
        select(ActivityProfile)
        .options(selectinload(ActivityProfile.measures).selectinload(ProfileMeasure.measure))
        .where(ActivityProfile.id == prof_id)
    ).scalar_one_or_none()
    if prof is None:
        raise not_found()
    return prof


@router.get("/profiles", response_model=list[ProfileOut])
def profiles(_: Principal = Depends(_read), db: Session = Depends(get_db)) -> list[ProfileOut]:
    rows = db.execute(
        select(ActivityProfile)
        .options(selectinload(ActivityProfile.measures).selectinload(ProfileMeasure.measure))
        .order_by(ActivityProfile.name)
    ).scalars()
    return [_profile_out(db, p) for p in rows]


@router.post("/profiles", response_model=ProfileOut, status_code=201)
def create_profile(body: ProfileIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ProfileOut:
    prof = svc.save_profile(db, p.actor, None, body.model_dump())
    db.commit()
    return _profile_out(db, _profile(db, prof.id))


@router.put("/profiles/{prof_id}", response_model=ProfileOut)
def update_profile(
    prof_id: uuid.UUID, body: ProfileIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProfileOut:
    svc.save_profile(db, p.actor, _profile(db, prof_id), body.model_dump())
    db.commit()
    return _profile_out(db, _profile(db, prof_id))


@router.put("/profiles/{prof_id}/measures", response_model=ProfileOut)
def set_profile_measure(
    prof_id: uuid.UUID, body: ProfileMeasureIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProfileOut:
    prof = _profile(db, prof_id)
    svc.set_profile_measure(
        db,
        p.actor,
        prof,
        _get(db, Measure, body.measure_id),
        type_override=body.type_override,
        second_months_override=body.second_months_override,
        repeat_months_override=body.repeat_months_override,
    )
    db.commit()
    return _profile_out(db, _profile(db, prof_id))


@router.delete("/profiles/{prof_id}/measures/{measure_id}", response_model=ProfileOut)
def remove_profile_measure(
    prof_id: uuid.UUID, measure_id: uuid.UUID, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ProfileOut:
    svc.remove_profile_measure(db, p.actor, _profile(db, prof_id), measure_id)
    db.commit()
    return _profile_out(db, _profile(db, prof_id))


@router.get("/profiles/{prof_id}/impact", response_model=ImpactOut)
def profile_impact(prof_id: uuid.UUID, _: Principal = Depends(_read), db: Session = Depends(get_db)) -> dict:
    prof = _profile(db, prof_id)
    return {"employees": len(svc.employees_for_profile_preview(db, prof)), "open_cases": 0}


@router.post("/profiles/{prof_id}/release", response_model=SyncOut)
def release_profile(
    prof_id: uuid.UUID, body: ReleaseIn, p: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> dict:
    result = svc.release_profile(db, p.actor, _profile(db, prof_id), body.released)
    db.commit()
    return result
