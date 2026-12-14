"""Additive enterprise-scale demo seeder for the bus-booking platform.

Target: 100 operators, 50 demo buses/operator (5,000 total), 300 routes,
30 days of daily trips (up to 150,000 trips) and corresponding seat inventory.

Safe properties:
- Never deletes or truncates data.
- Reuses existing demo operators and MH99SD#### buses from the previous seeder.
- Leaves non-demo buses and all customer/booking/payment records untouched.
- Idempotent: checks natural keys before inserting; can be rerun after interruption.
- Commits core data, then each service day independently.
- --dry-run is a read-only plan; --apply is required for writes.

Run from backend/: PYTHONPATH=. python scripts/seed_data.py --dry-run
Then:             PYTHONPATH=. python scripts/seed_data.py --apply
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import insert, select

from app.core.security import hash_password
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import (
    Amenity, Bus, BusSeat, Operator, OperatorApproval, OperatorSettings,
    OperatorStop, Route, RouteFare, RouteStop, Stop, Trip, TripSeatInventory,
    TripStop, User, Role, user_roles, bus_amenities,
)

TARGET_OPERATORS = 100
BUSES_PER_OPERATOR = 50
DAYS = 30
BATCH_SIZE = 10_000

# The first ten are retained from the user's already committed demo dataset.
BASE_COMPANIES = [
    ("Narmada Travels", "narmada"),
    ("VRL Travels", "vrl"),
    ("Purple Travels", "purple"),
    ("Neeta Tours and Travels", "neeta"),
    ("Prasanna Purple", "prasanna"),
    ("Hans Travels", "hans"),
    ("Sharma Travels", "sharma"),
    ("SRS Travels", "srs"),
    ("National Travels", "national"),
    ("Rahul Travels", "rahul"),
]

# Additional names are fictional demo tenants, not claims about real fleets.
PREFIXES = [
    "Deccan", "Sahyadri", "Konkan", "Dakshin", "Bharat", "Metro",
    "Highway", "Sunrise", "Silverline", "Western", "Eastern", "Northern",
    "Southern", "Central", "Royalway", "Bluepeak", "Greenline", "Aarav",
]
SUFFIXES = ["Roadlines", "Mobility", "Travels", "Transit", "Express"]

def build_companies():
    companies = list(BASE_COMPANIES)
    used = {slug for _, slug in companies}
    for prefix in PREFIXES:
        for suffix in SUFFIXES:
            if len(companies) >= TARGET_OPERATORS:
                break
            name = f"{prefix} {suffix}"
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            if slug not in used:
                companies.append((name, slug))
                used.add(slug)
        if len(companies) >= TARGET_OPERATORS:
            break
    if len(companies) != TARGET_OPERATORS:
        raise RuntimeError("Could not generate 100 unique demo company names")
    return companies

COMPANIES = build_companies()

CITIES = [
    "Mumbai", "Pune", "Latur", "Nagpur", "Nashik", "Chhatrapati Sambhajinagar",
    "Solapur", "Kolhapur", "Nanded", "Amravati", "Akola", "Thane", "Navi Mumbai",
    "Satara", "Sangli", "Jalgaon", "Dhule", "Ahmednagar", "Ratnagiri", "Panaji",
    "Margao", "Belagavi", "Hubballi", "Dharwad", "Bengaluru", "Mysuru", "Mangaluru",
    "Chennai", "Coimbatore", "Madurai", "Salem", "Tiruchirappalli", "Tirunelveli",
    "Hyderabad", "Warangal", "Vijayawada", "Visakhapatnam", "Guntur", "Tirupati",
    "Kochi", "Thrissur", "Kozhikode", "Thiruvananthapuram", "Kannur", "Kollam",
    "Delhi", "Chandigarh", "Jaipur", "Jodhpur", "Udaipur", "Ajmer", "Kota",
    "Agra", "Lucknow", "Kanpur", "Varanasi", "Prayagraj", "Dehradun", "Haridwar",
    "Amritsar", "Ludhiana", "Jalandhar", "Gurugram", "Noida", "Faridabad", "Meerut",
    "Kolkata", "Howrah", "Durgapur", "Asansol", "Siliguri", "Bhubaneswar", "Cuttack",
    "Puri", "Patna", "Gaya", "Ranchi", "Jamshedpur", "Guwahati", "Shillong",
    "Ahmedabad", "Surat", "Vadodara", "Rajkot", "Bhavnagar", "Indore", "Bhopal",
    "Ujjain", "Gwalior", "Jabalpur", "Raipur", "Bilaspur", "Jodhpur", "Bikaner",
    "Kurnool", "Nellore", "Anantapur", "Kakinada", "Rourkela", "Sambalpur", "Tumakuru",
]
CITIES = list(dict.fromkeys(CITIES))[:100]

AMENITIES = [
    ("WiFi", "On-board wireless internet"),
    ("Charging Point", "Passenger charging point"),
    ("Water Bottle", "Complimentary drinking water"),
    ("Blanket", "Passenger blanket"),
    ("Pillow", "Passenger pillow"),
    ("Reading Light", "Individual reading light"),
    ("Live Tracking", "GPS-based vehicle tracking"),
    ("CCTV", "On-board CCTV"),
    ("Air Conditioning", "Air-conditioned cabin"),
    ("Entertainment", "On-board entertainment"),
    ("First Aid", "First-aid kit"),
    ("Fire Extinguisher", "Safety fire extinguisher"),
    ("Water Dispenser", "Drinking water dispenser"),
    ("Emergency Exit", "Marked emergency exit"),
    ("Reading Magazine", "Reading material"),
]
BUS_MODELS = [
    "Volvo 9600 Multi-Axle", "Volvo 9400 B8R", "Scania Metrolink",
    "Mercedes-Benz Luxury Coach", "BharatBenz AC Sleeper",
    "Ashok Leyland AC Seater", "Tata Starbus", "Eicher Skyline Pro",
    "Premium AC Sleeper", "Executive Semi-Sleeper",
]

# Keep the first 20 route pairs aligned with the previous 10-operator seeder.
LEGACY_ROUTE_TRIPLES = [
    ("Mumbai", "Lonavala", "Pune"), ("Pune", "Solapur", "Latur"),
    ("Mumbai", "Nashik", "Indore"), ("Nagpur", "Amravati", "Akola"),
    ("Pune", "Satara", "Kolhapur"), ("Mumbai", "Thane", "Nashik"),
    ("Pune", "Ahmednagar", "Chhatrapati Sambhajinagar"), ("Latur", "Nanded", "Hyderabad"),
    ("Bengaluru", "Mysuru", "Coimbatore"), ("Chennai", "Vellore", "Bengaluru"),
    ("Hyderabad", "Vijayawada", "Visakhapatnam"), ("Kochi", "Thrissur", "Coimbatore"),
    ("Delhi", "Agra", "Jaipur"), ("Jaipur", "Ajmer", "Udaipur"),
    ("Delhi", "Chandigarh", "Amritsar"), ("Lucknow", "Kanpur", "Agra"),
    ("Kolkata", "Durgapur", "Asansol"), ("Bhubaneswar", "Cuttack", "Puri"),
    ("Ahmedabad", "Vadodara", "Surat"), ("Indore", "Ujjain", "Bhopal"),
]


def route_triple(operator_index: int, route_index: int):
    if operator_index < 10 and route_index < 2:
        return LEGACY_ROUTE_TRIPLES[operator_index * 2 + route_index]
    n = len(CITIES)
    source_i = (operator_index * 11 + route_index * 23) % n
    via_i = (source_i + 7 + route_index) % n
    dest_i = (source_i + 19 + route_index * 3) % n
    if len({source_i, via_i, dest_i}) < 3:
        dest_i = (via_i + 13) % n
    return CITIES[source_i], CITIES[via_i], CITIES[dest_i]


def get_or_create_stop(db, city: str) -> Stop:
    name = f"{city} Central Bus Stand"
    stop = db.scalar(select(Stop).where(Stop.city == city, Stop.stop_name == name))
    if stop:
        if stop.status != "APPROVED":
            stop.status = "APPROVED"
            stop.reviewed_at = datetime.utcnow()
        return stop
    stop = Stop(city=city, stop_name=name, address=f"{name}, India",
                status="APPROVED", reviewed_at=datetime.utcnow())
    db.add(stop)
    db.flush()
    return stop


def ensure_operator_stop(db, operator_id: int, stop_id: int):
    link = db.scalar(select(OperatorStop).where(
        OperatorStop.operator_id == operator_id, OperatorStop.stop_id == stop_id))
    if not link:
        db.add(OperatorStop(operator_id=operator_id, stop_id=stop_id,
                            approval_status="APPROVED", approved_at=datetime.utcnow()))
    elif link.approval_status != "APPROVED":
        link.approval_status = "APPROVED"
        link.approved_at = datetime.utcnow()


def get_or_create_operator(db, name: str, slug: str, owner_role: Role, admin: User | None):
    operator = db.scalar(select(Operator).where(Operator.company_name == name))
    created = operator is None
    if operator is None:
        email = f"demo.owner.{slug}@example.test"
        owner = db.scalar(select(User).where(User.email == email))
        if owner is None:
            owner = User(first_name=f"{slug[:40].title()} Demo", last_name="Owner",
                         account_type="OPERATOR", email=email, mobile_number=None,
                         password_hash=hash_password(
                            settings.SEED_DEMO_OWNER_PASSWORD
                            or (_ for _ in ()).throw(RuntimeError(
                                "Set SEED_DEMO_OWNER_PASSWORD in backend/.env before creating demo owners."
                            ))
                        ), status="ACTIVE")
            db.add(owner)
            db.flush()
        operator = Operator(
            primary_owner_id=owner.id, owner_account_type="OPERATOR", company_name=name,
            legal_name=f"{name} Demo Private Limited", registration_number=f"DEMO-ENT-{slug.upper()}",
            status="APPROVED",
        )
        db.add(operator)
        db.flush()
    else:
        # Do not silently reactivate a manually suspended/rejected real tenant.
        if operator.status not in ("APPROVED",):
            # Only the known synthetic companies are normalized by this seeder.
            if name in [n for n, _ in BASE_COMPANIES] or operator.registration_number and operator.registration_number.startswith("DEMO-ENT-"):
                operator.status = "APPROVED"

    membership = db.execute(select(user_roles.c.user_id).where(
        user_roles.c.user_id == operator.primary_owner_id,
        user_roles.c.role_id == owner_role.id,
        user_roles.c.account_type == "OPERATOR",
        user_roles.c.scope == "OPERATOR",
    )).first()
    if not membership:
        db.execute(user_roles.insert().values(
            user_id=operator.primary_owner_id, role_id=owner_role.id,
            account_type="OPERATOR", scope="OPERATOR"))

    if not db.scalar(select(OperatorSettings.id).where(OperatorSettings.operator_id == operator.id)):
        db.add(OperatorSettings(operator_id=operator.id, turnaround_buffer_minutes=60))
    if admin and not db.scalar(select(OperatorApproval.id).where(
        OperatorApproval.operator_id == operator.id, OperatorApproval.decision == "APPROVED")):
        db.add(OperatorApproval(operator_id=operator.id, admin_id=admin.id,
            admin_account_type="ADMIN", decision="APPROVED",
            remarks="Approved synthetic enterprise demo operator."))
    return operator, created


def ensure_bus_seats(db, bus: Bus):
    existing = list(db.scalars(select(BusSeat).where(BusSeat.bus_id == bus.id).order_by(BusSeat.id)))
    if existing:
        return existing
    columns = 2 if bus.layout_type == "SLEEPER" else 4
    seat_type = "SLEEPER" if bus.layout_type == "SLEEPER" else "SEATER"
    rows = []
    for idx in range(bus.total_seats):
        row, col = divmod(idx, columns)
        rows.append(BusSeat(
            bus_id=bus.id, seat_number=f"{row + 1}{chr(65 + col)}", seat_type=seat_type,
            floor_number=1, row_number=row + 1, column_number=col + 1,
            is_window=col in (0, columns - 1), is_active=True,
        ))
    db.add_all(rows)
    db.flush()
    return rows


def batched(items, size=BATCH_SIZE):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def main():
    parser = argparse.ArgumentParser(description="Additive enterprise seed: 100 operators / 5,000 buses / 30 days")
    parser.add_argument("--dry-run", action="store_true", help="Read-only plan; makes no changes")
    parser.add_argument("--apply", action="store_true", help="Apply additive enterprise data")
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--operators", type=int, default=TARGET_OPERATORS,
                        help="Number of synthetic demo operators to provision (1–100)")
    parser.add_argument("--buses-per-operator", type=int, default=BUSES_PER_OPERATOR,
                        help="Synthetic demo buses per operator (1–50)")
    parser.add_argument("--start-date", type=date.fromisoformat, default=date.today() + timedelta(days=1))
    args = parser.parse_args()
    if args.days < 1 or args.days > 90:
        parser.error("--days must be between 1 and 90")
    if args.operators < 1 or args.operators > TARGET_OPERATORS:
        parser.error(f"--operators must be between 1 and {TARGET_OPERATORS}")
    if args.buses_per_operator < 1 or args.buses_per_operator > BUSES_PER_OPERATOR:
        parser.error(f"--buses-per-operator must be between 1 and {BUSES_PER_OPERATOR}")
    if args.dry_run == args.apply:
        parser.error("Choose exactly one: --dry-run or --apply")

    db = SessionLocal()
    try:
        current_operators = db.query(Operator).count()
        current_buses = db.query(Bus).count()
        current_trips = db.query(Trip).count()
        if args.dry_run:
            print("ENTERPRISE SEED PLAN (READ ONLY — no inserts or updates)")
            print(f"Operators target:          {args.operators} (currently {current_operators})")
            print(f"Demo buses target:         {args.operators * args.buses_per_operator:,} (current total buses incl. non-demo: {current_buses:,})")
            print(f"Routes target:             {args.operators * 3:,}")
            print(f"Cities:                    {len(CITIES)}")
            print(f"Service dates:             {args.start_date} through {args.start_date + timedelta(days=args.days - 1)} ({args.days} days)")
            print(f"Maximum new daily trips:   {args.operators * args.buses_per_operator:,}")
            print(f"Maximum new trips:         {args.operators * args.buses_per_operator * args.days:,}")
            print(f"Approx. seat inventory:    {args.operators * args.buses_per_operator * args.days * 38:,} (about 38 seats/bus average)")
            print(f"Existing trips:            {current_trips:,} (will be preserved and reused by bus/date)")
            print("Run with --apply only after reviewing this plan and backing up MySQL.")
            return

        owner_role = db.scalar(select(Role).where(
            Role.role_name == "OPERATOR_OWNER", Role.scope == "OPERATOR", Role.status == "ACTIVE"))
        if not owner_role:
            raise RuntimeError("Active OPERATOR_OWNER role not found; run role setup first.")
        admin = db.scalar(select(User).where(User.account_type == "ADMIN", User.status == "ACTIVE").order_by(User.id))
        counts = defaultdict(int)

        # 1. Shared city stops.
        stops_by_city = {}
        for city in CITIES:
            stops_by_city[city] = get_or_create_stop(db, city)
        db.flush()

        # 2. Amenities (shared reference data).
        amenities = {}
        for name, description in AMENITIES:
            row = db.scalar(select(Amenity).where(Amenity.amenity_name == name))
            if not row:
                row = Amenity(amenity_name=name, description=description, status="ACTIVE")
                db.add(row); db.flush(); counts["amenities"] += 1
            amenities[name] = row

        # 3. Operators and 3 routes/operator.
        operator_rows = []
        routes_by_operator = {}
        selected_companies = COMPANIES[:args.operators]
        for op_index, (company_name, slug) in enumerate(selected_companies):
            operator, created = get_or_create_operator(db, company_name, slug, owner_role, admin)
            counts["operators"] += int(created)
            operator_rows.append((op_index, operator, slug))
            company_routes = []
            for route_index in range(3):
                source, via, destination = route_triple(op_index, route_index)
                route_name = f"{company_name} | {source} - {destination}"
                route = db.scalar(select(Route).where(
                    Route.operator_id == operator.id, Route.route_name == route_name))
                if not route:
                    route = Route(operator_id=operator.id, route_name=route_name,
                                  source_city=source, destination_city=destination, status="ACTIVE")
                    db.add(route); db.flush(); counts["routes"] += 1
                else:
                    if route.status == "DRAFT":
                        route.status = "ACTIVE"
                route_stops = list(db.scalars(select(RouteStop).where(
                    RouteStop.route_id == route.id).order_by(RouteStop.stop_sequence)))
                if not route_stops:
                    for seq, city in enumerate((source, via, destination), 1):
                        stop = stops_by_city.get(city) or get_or_create_stop(db, city)
                        ensure_operator_stop(db, operator.id, stop.id); db.flush()
                        rs = RouteStop(operator_id=operator.id, route_id=route.id, stop_id=stop.id,
                                       stop_sequence=seq, is_boarding_allowed=True, is_dropping_allowed=True)
                        db.add(rs); db.flush(); route_stops.append(rs); counts["route_stops"] += 1
                else:
                    for rs in route_stops:
                        ensure_operator_stop(db, operator.id, rs.stop_id)
                for i in range(len(route_stops)):
                    for j in range(i + 1, len(route_stops)):
                        exists = db.scalar(select(RouteFare.id).where(
                            RouteFare.route_id == route.id,
                            RouteFare.boarding_route_stop_id == route_stops[i].id,
                            RouteFare.dropping_route_stop_id == route_stops[j].id))
                        if not exists:
                            db.add(RouteFare(route_id=route.id,
                                boarding_route_stop_id=route_stops[i].id,
                                dropping_route_stop_id=route_stops[j].id,
                                fare_amount=Decimal(str(350 + op_index * 7 + route_index * 55 + (j-i)*160)),
                                currency="INR"))
                            counts["fares"] += 1
                company_routes.append((route, route_stops))
            routes_by_operator[operator.id] = company_routes
        db.commit()
        print(f"Core data committed: operators +{counts['operators']}, routes +{counts['routes']}, route stops +{counts['route_stops']}, fares +{counts['fares']}")

        # 4. Ensure exactly 50 synthetic demo buses per operator; preserve unrelated buses.
        all_demo_buses = []
        for op_index, operator, slug in operator_rows:
            existing_demo = list(db.scalars(select(Bus).where(
                Bus.operator_id == operator.id,
                (Bus.registration_number.like("MH99SD%") | Bus.registration_number.like("MH88ED%"))
            )))
            existing_demo.sort(key=lambda b: int(re.search(r"(\d+)$", b.registration_number).group(1)))
            # Keep pre-existing demo buses; never alter unrelated operator-owned buses.
            needed = max(0, args.buses_per_operator - len(existing_demo))
            for n in range(needed):
                serial = op_index * args.buses_per_operator + len(existing_demo) + 1
                layout_cycle = (serial + op_index) % 10
                layout = "SLEEPER" if layout_cycle in (1, 3, 6, 8) else ("SEMI_SLEEPER" if layout_cycle in (4, 9) else "SEATER")
                total_seats = 36 if layout == "SLEEPER" else 40
                model = BUS_MODELS[(serial - 1) % len(BUS_MODELS)]
                bus = Bus(
                    operator_id=operator.id,
                    bus_name=f"{company_name_prefix(operator.company_name)} {model} {len(existing_demo)+n+1:02d}",
                    registration_number=f"MH88ED{serial:06d}",
                    bus_type="NON_AC" if serial % 7 == 0 else "AC",
                    layout_type=layout, total_seats=total_seats, status="ACTIVE",
                )
                db.add(bus); db.flush(); counts["buses"] += 1
                existing_demo.append(bus)
            for bus in existing_demo:
                all_demo_buses.append((op_index, operator, bus))
        db.commit()

        # Stable per-operator fleet positions, computed once (not repeatedly per trip).
        next_position = defaultdict(int)
        bus_position_by_id = {}
        for _, operator, bus in all_demo_buses:
            bus_position_by_id[bus.id] = next_position[operator.id]
            next_position[operator.id] += 1

        # 5. Ensure seats and amenity links for every synthetic demo bus.
        seats_by_bus = {}
        for _, _, bus in all_demo_buses:
            had_seats = db.scalar(select(BusSeat.id).where(BusSeat.bus_id == bus.id).limit(1)) is not None
            bus_seats = ensure_bus_seats(db, bus)
            seats_by_bus[bus.id] = [s.id for s in bus_seats]
            if not had_seats:
                counts["seats"] += len(bus_seats)
            for amenity_name in ("WiFi", "Charging Point", "Live Tracking", "First Aid"):
                amenity = amenities[amenity_name]
                if not db.execute(select(bus_amenities.c.bus_id).where(
                    bus_amenities.c.bus_id == bus.id,
                    bus_amenities.c.amenity_id == amenity.id)).first():
                    db.execute(bus_amenities.insert().values(bus_id=bus.id, amenity_id=amenity.id))
        db.commit()

        # 6. Schedule each demo bus once per day for the 30-day horizon.
        # Each date is its own transaction: safe to resume after interruption.
        start = args.start_date
        for day_offset in range(args.days):
            service_date = start + timedelta(days=day_offset)
            existing_pairs = set(db.execute(select(Trip.bus_id, Trip.service_date).where(
                Trip.service_date == service_date)).all())
            trip_objects = []
            trip_meta = []
            for op_index, operator, bus in all_demo_buses:
                if (bus.id, service_date) in existing_pairs:
                    continue
                company_routes = routes_by_operator[operator.id]
                # Spread each operator's fleet across its three routes.
                bus_position = bus_position_by_id[bus.id]
                route_index = min(2, bus_position // 17)
                route, route_stops = company_routes[route_index]
                within_route = bus_position - route_index * 17
                departure = datetime.combine(service_date, time(5 + (within_route % 17), 0))
                arrival = departure + timedelta(hours=8)
                trip = Trip(operator_id=operator.id, route_id=route.id, bus_id=bus.id,
                            service_date=service_date, departure_datetime=departure,
                            arrival_datetime=arrival, status="SCHEDULED")
                trip_objects.append(trip)
                trip_meta.append((trip, route, route_stops, bus))
            if not trip_objects:
                print(f"{service_date}: already seeded; skipping")
                continue
            db.add_all(trip_objects)
            db.flush()  # assigns trip IDs before child inserts

            trip_stop_rows = []
            inventory_rows = []
            for trip, route, route_stops, bus in trip_meta:
                for idx, route_stop in enumerate(route_stops):
                    trip_stop_rows.append({
                        "trip_id": trip.id, "route_id": route.id,
                        "route_stop_id": route_stop.id, "stop_sequence": idx + 1,
                        "arrival_datetime": None if idx == 0 else trip.departure_datetime + timedelta(hours=4 if idx == 1 else 8),
                        "departure_datetime": trip.departure_datetime if idx == 0 else (trip.departure_datetime + timedelta(hours=4, minutes=10) if idx == 1 else None),
                    })
                for seat_id in seats_by_bus[bus.id]:
                    inventory_rows.append({"trip_id": trip.id, "bus_id": bus.id, "bus_seat_id": seat_id})
            for chunk in batched(trip_stop_rows):
                db.execute(insert(TripStop), chunk)
            for chunk in batched(inventory_rows):
                db.execute(insert(TripSeatInventory), chunk)
            db.commit()
            counts["trips"] += len(trip_objects)
            counts["trip_stops"] += len(trip_stop_rows)
            counts["inventory"] += len(inventory_rows)
            print(f"{service_date}: committed {len(trip_objects):,} trips, {len(trip_stop_rows):,} trip stops, {len(inventory_rows):,} inventory rows")

        print("\nENTERPRISE SEED COMPLETE")
        print(f"Operators total: {db.query(Operator).count():,}")
        print(f"Demo buses total: {sum(1 for _,_,b in all_demo_buses):,}")
        print(f"Routes total: {db.query(Route).count():,}")
        print(f"Trips total: {db.query(Trip).count():,}")
        print("Rows added in this run:")
        for key in ("operators", "buses", "seats", "routes", "route_stops", "fares", "trips", "trip_stops", "inventory", "amenities"):
            print(f"  {key:18s} {counts[key]:,}")
        print("Demo owner login pattern: demo.owner.<company-slug>@example.test")
        print("Demo owner password is configured through local environment settings.")
        print("All generated registrations/schedules are fictional demo data.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def company_name_prefix(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", " ", name).strip().split()[0]


if __name__ == "__main__":
    main()
