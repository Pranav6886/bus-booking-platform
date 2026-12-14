
from io import BytesIO
from datetime import timezone
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)

from app.models.booking import Booking
from app.models.booking_passenger import BookingPassenger
from app.models.booking_segment import BookingSegment
from app.models.payment import Payment
from app.models.bus_seat import BusSeat
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.route_stop import RouteStop
from app.models.stop import Stop
from app.models.bus import Bus
from app.models.operator import Operator
from app.core.config import settings


def generate_ticket_pdf(db, booking_id: int) -> BytesIO:
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise ValueError("Booking not found")

    if booking.status != "CONFIRMED":
        raise ValueError("Ticket is available only for confirmed bookings")

    passengers = db.query(BookingPassenger).filter(
        BookingPassenger.booking_id == booking_id
    ).all()

    segments = db.query(BookingSegment).filter(
        BookingSegment.booking_id == booking_id
    ).all()

    payment = db.query(Payment).filter(
        Payment.booking_id == booking_id,
        Payment.status == "SUCCESS",
    ).first()

    if not payment:
        raise ValueError("Successful payment not found")

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TicketTitle",
        parent=styles["Title"],
        textColor=colors.HexColor("#163A70"),
        fontSize=22,
        spaceAfter=8,
    )

    subtitle_style = ParagraphStyle(
        "TicketSubtitle",
        parent=styles["Normal"],
        textColor=colors.HexColor("#555555"),
        fontSize=10,
    )

    story = []

    story.append(Paragraph("GoBus", title_style))
    story.append(Paragraph("E-TICKET / BOOKING CONFIRMATION", subtitle_style))
    story.append(Spacer(1, 8 * mm))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#163A70")))
    story.append(Spacer(1, 6 * mm))

    booking_data = [
        ["Booking Reference", booking.booking_reference],
        ["Booking ID", str(booking.id)],
        ["Trip ID", str(booking.trip_id)],
        ["Booking Status", booking.status],
        ["Total Fare", f"{booking.currency} {booking.total_fare}"],
        ["Payment Status", payment.status],
    ]

    trip = db.get(Trip, booking.trip_id)
    bus = db.get(Bus, trip.bus_id) if trip else None
    operator = db.get(Operator, trip.operator_id) if trip else None

    booking_data.extend([
        ["Operator", operator.company_name if operator else "Unavailable"],
        ["Bus", bus.bus_name if bus else "Unavailable"],
        ["Bus Registration", bus.registration_number if bus else "Unavailable"],
    ])
    if trip:
        local_timezone = ZoneInfo(settings.APP_TIMEZONE)
        departure_local = trip.departure_datetime.replace(tzinfo=timezone.utc).astimezone(local_timezone)
        arrival_local = trip.arrival_datetime.replace(tzinfo=timezone.utc).astimezone(local_timezone)
        booking_data.extend([
            ["Journey Date", trip.service_date.strftime("%d %b %Y")],
            ["Departure", departure_local.strftime("%d %b %Y, %I:%M %p")],
            ["Arrival", arrival_local.strftime("%d %b %Y, %I:%M %p")],
        ])

    booking_table = Table(
        booking_data,
        colWidths=[55 * mm, 105 * mm],
    )

    booking_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF1FA")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#163A70")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 9),
    ]))

    story.append(Paragraph("Booking Information", styles["Heading2"]))
    story.append(booking_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph("Passenger Details", styles["Heading2"]))

    passenger_data = [
        ["Passenger", "Age", "Gender", "Fare"]
    ]

    for passenger in passengers:
        passenger_data.append([
            passenger.passenger_name,
            str(passenger.passenger_age or "-"),
            passenger.passenger_gender or "-",
            f"INR {passenger.fare_amount}",
        ])

    passenger_table = Table(
        passenger_data,
        colWidths=[65 * mm, 20 * mm, 40 * mm, 35 * mm],
    )

    passenger_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A70")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))

    story.append(passenger_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph("Journey and Seat Details", styles["Heading2"]))

    journey_data = [
        ["Passenger", "Seat", "Boarding Point", "Dropping Point"]
    ]

    def get_stop_display_name(trip_stop_id, trip_id):
        result = (
            db.query(Stop.stop_name, Stop.city)
            .join(RouteStop, RouteStop.stop_id == Stop.id)
            .join(TripStop, TripStop.route_stop_id == RouteStop.id)
            .filter(
                TripStop.id == trip_stop_id,
                TripStop.trip_id == trip_id,
            )
            .first()
        )

        if not result:
            return "Stop unavailable"

        return f"{result.stop_name}, {result.city}"

    for segment in segments:
        passenger = db.get(BookingPassenger, segment.passenger_id)
        seat = db.get(BusSeat, segment.bus_seat_id)

        passenger_name = (
            passenger.passenger_name if passenger else "Passenger unavailable"
        )
        seat_number = seat.seat_number if seat else "Seat unavailable"

        boarding_name = get_stop_display_name(
            segment.boarding_trip_stop_id, segment.trip_id
        )
        dropping_name = get_stop_display_name(
            segment.dropping_trip_stop_id, segment.trip_id
        )

        journey_data.append([
            passenger_name,
            seat_number,
            boarding_name,
            dropping_name,
        ])

    journey_table = Table(
        journey_data,
        colWidths=[32 * mm, 28 * mm, 50 * mm, 50 * mm],
    )

    journey_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A70")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))

    story.append(journey_table)
    story.append(Spacer(1, 12 * mm))

    story.append(Paragraph(
        "Thank you for booking with Bus Booking Platform.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "This is a computer-generated ticket.",
        subtitle_style,
    ))

    document.build(story)
    buffer.seek(0)

    return buffer
