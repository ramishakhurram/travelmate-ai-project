from history import init_app, save_plan, setup_admin
from flask import Flask, render_template, request
from pathlib import Path
from dotenv import load_dotenv
import sys
import os
import math
import csv

app = Flask(__name__)
init_app(app)


# ==============================
# GEMINI API CONNECTION
# ==============================

load_dotenv(Path(__file__).parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

client = None

if api_key:
    try:
        import markdown
        import bleach
        from google import genai

        client = genai.Client(
            api_key=api_key,
            http_options={"timeout": 30000}
        )

    except (ImportError, ValueError):
        print("Check Gemini libraries and API key.")


# ==============================
# DESTINATION DATABASE
# ==============================

destination_data = {

    "Hunza": {
        "interests": [
            "Nature", "Photography", "Relaxation"
        ],
        "hotel": 4000,
        "food": 1500,
        "activity": 1000,
        "attractions": [
            "Attabad Lake",
            "Baltit Fort",
            "Passu Cones",
            "Karimabad"
        ]
    },

    "Skardu": {
        "interests": [
            "Adventure", "Nature", "Photography"
        ],
        "hotel": 5000,
        "food": 1800,
        "activity": 1500,
        "attractions": [
            "Shangrila Lake",
            "Shigar Fort",
            "Katpana Desert",
            "Deosai National Park"
        ]
    },

    "Islamabad": {
        "interests": [
            "Relaxation", "Nature", "Photography"
        ],
        "hotel": 3500,
        "food": 1200,
        "activity": 800,
        "attractions": [
            "Faisal Mosque",
            "Daman-e-Koh",
            "Pakistan Monument",
            "Rawal Lake"
        ]
    },

    "Lahore": {
        "interests": [
            "History", "Food"
        ],
        "hotel": 3000,
        "food": 1200,
        "activity": 700,
        "attractions": [
            "Badshahi Mosque",
            "Lahore Fort",
            "Minar-e-Pakistan",
            "Food Street"
        ]
    }
}


# ==============================
# WEBSITE PAGES
# ==============================

@app.route("/")
@app.route("/index.html")
def home():
    return render_template("index.html")


@app.route("/planner.html")
def planner():
    return render_template("planner.html")


@app.route("/destinations.html")
def destinations():
    return render_template("destinations.html")


@app.route("/about.html")
def about():
    return render_template("about.html")


@app.route("/contact.html")
def contact():
    return render_template("contact.html")


# ==============================
# TRANSPORTATION CALCULATOR
# ==============================

def calculate_transport(
    departure, destination, transport, travelers
):

    if departure == destination:
        return 0, "Local travel only"

    distance_cost = {
        "Karachi": 5000,
        "Lahore": 2000,
        "Islamabad": 1500,
        "Peshawar": 2500,
        "Quetta": 5000
    }

    base = distance_cost[departure]

    if destination in ["Hunza", "Skardu"]:
        base += 3500

    if transport == "Bus":
        cost = base * travelers * 2
        suggestion = "Economical bus transportation."

    elif transport == "Train":
        cost = int(base * 0.8) * travelers * 2
        suggestion = "Economical railway transportation."

    elif transport == "Car":
        cars = math.ceil(travelers / 4)
        cost = base * 5 * cars
        suggestion = "Private car with shared expenses."

    else:
        cost = (base * 3 + 5000) * travelers * 2
        suggestion = "Air travel with road transfers."

    return cost, suggestion


# ==============================
# BUDGET CALCULATOR
# ==============================

def calculate_budget(
    departure, destination,
    travelers, days, hotel, transport
):

    data = destination_data[destination]

    hotel_multiplier = {
        "Budget": 1,
        "Standard": 1.5,
        "Luxury": 2.5
    }

    rooms = math.ceil(travelers / 2)

    nights = max(days - 1, 0)

    hotel_cost = int(
        data["hotel"] *
        hotel_multiplier[hotel] *
        nights * rooms
    )

    food_cost = (
        data["food"] * days * travelers
    )

    activity_cost = (
        data["activity"] * days * travelers
    )

    transport_cost, transport_recommendation = (
        calculate_transport(
            departure,
            destination,
            transport,
            travelers
        )
    )

    subtotal = (
        hotel_cost +
        food_cost +
        activity_cost +
        transport_cost
    )

    miscellaneous_cost = int(subtotal * 0.10)

    total_cost = subtotal + miscellaneous_cost

    return {
        "hotel_cost": hotel_cost,
        "food_cost": food_cost,
        "activity_cost": activity_cost,
        "transport_cost": transport_cost,
        "miscellaneous_cost": miscellaneous_cost,
        "total_cost": total_cost,
        "transport_recommendation": transport_recommendation
    }


# ==============================
# GEMINI AI TRAVEL ASSISTANT
# ==============================

def generate_ai_plan(
    destination, budget, days,
    travelers, interest, hotel, transport
):

    prompt = f"""
    You are TravelMate AI.

    Destination: {destination}
    Budget: {budget} PKR
    Duration: {days} days
    Travelers: {travelers}
    Interest: {interest}
    Hotel: {hotel}
    Transportation: {transport}

    Generate a personalized travel plan including:

    1. Daily itinerary
    2. Recommended activities
    3. Local food suggestions
    4. Money-saving tips
    5. Travel safety tips

    Use simple English and Markdown formatting.

    Do not invent live prices or booking availability.
    """

    try:

        if client is None:
            return "AI suggestions unavailable."

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        ai_text = (
            response.text or
            "No AI suggestions received."
        )

        ai_html = markdown.markdown(ai_text)

        return bleach.clean(
            ai_html,
            tags=[
                "h1", "h2", "h3", "h4",
                "p", "ul", "ol", "li",
                "strong", "em", "hr", "br",
                "blockquote", "code"
            ],
            attributes={},
            strip=True
        )

    except Exception as e:

        print(
            "Gemini Error:",
            type(e).__name__,
            getattr(e, "code", "Unknown"),
            getattr(e, "status", "Unknown")
        )

        return (
            "AI temporarily unavailable. "
            "Use the standard travel plan."
        )


# ==============================
# GENERATE TRAVEL PLAN
# ==============================

@app.route("/generate-plan", methods=["POST"])
def generate_plan():

    name = request.form.get("name", "").strip()

    departure = request.form.get("departure")

    destination = request.form.get("destination")

    interest = request.form.get("interest")

    hotel = request.form.get("hotel")

    transport = request.form.get("transport")

    travel_type = request.form.get("travel_type")

    try:

        budget = int(
            request.form.get("budget", "")
        )

        days = int(
            request.form.get("days", "")
        )

        travelers = int(
            request.form.get("travelers", "")
        )

    except ValueError:

        return "Please enter valid numeric values.", 400


    # INPUT VALIDATION

    if not 1000 <= budget <= 9223372036854775807:
        return "Invalid budget.", 400

    if not 1 <= days <= 30:
        return "Invalid trip duration.", 400

    if not 1 <= travelers <= 20:
        return "Invalid number of travelers.", 400

    if departure not in [
        "Karachi",
        "Lahore",
        "Islamabad",
        "Peshawar",
        "Quetta"
    ]:
        return "Invalid departure city.", 400

    if hotel not in [
        "Budget",
        "Standard",
        "Luxury"
    ]:
        return "Invalid hotel preference.", 400

    if transport not in [
        "Auto",
        "Bus",
        "Train",
        "Car",
        "Flight"
    ]:
        return "Invalid transportation preference.", 400

    if destination not in destination_data and destination != "Auto":
        return "Invalid destination.", 400

    if not name or interest not in [
        "Nature",
        "Adventure",
        "History",
        "Food",
        "Relaxation",
        "Photography"
    ]:
        return "Invalid travel preferences.", 400

    if travel_type not in [
        "Solo",
        "Family",
        "Friends",
        "Couple"
    ]:
        return "Invalid travel type.", 400


    # AUTOMATIC DESTINATION SELECTION

    if destination == "Auto":
        candidates = list(destination_data)

    else:
        candidates = [destination]

    possible_plans = []

    for place in candidates:

        if transport == "Auto":

            modes = [
                "Bus",
                "Car",
                "Flight"
            ]

            if place in ["Lahore", "Islamabad"]:
                modes.append("Train")

        else:
            modes = [transport]

        for mode in modes:

            if mode == "Train" and place in [
                "Hunza", "Skardu"
            ]:
                continue

            costs = calculate_budget(
                departure,
                place,
                travelers,
                days,
                hotel,
                mode
            )

            interest_match = (
                interest in
                destination_data[place]["interests"]
            )

            affordable = (
                costs["total_cost"] <= budget
            )

            possible_plans.append({

                "destination": place,

                "transport": mode,

                "costs": costs,

                "score": (
                    affordable,
                    interest_match,
                    -costs["total_cost"]
                )
            })

    if not possible_plans:

        return (
            "Direct train travel is not available "
            "for this destination."
        ), 400


    # BEST TRAVEL PLAN

    best_plan = max(
        possible_plans,
        key=lambda plan: plan["score"]
    )

    destination = best_plan["destination"]

    transport = best_plan["transport"]

    costs = best_plan["costs"]

    total_cost = costs["total_cost"]

    remaining_budget = budget - total_cost


    # HOTEL RECOMMENDATION

    if hotel == "Budget":

        hotel_recommendation = (
            "Affordable guest houses and budget hotels."
        )

    elif hotel == "Standard":

        hotel_recommendation = (
            "Comfortable mid-range hotels."
        )

    else:

        hotel_recommendation = (
            "Premium hotels and luxury resorts."
        )


    # TOURIST ATTRACTIONS

    attractions = destination_data[
        destination
    ]["attractions"]


    # DAILY ITINERARY

    itinerary = []

    for day in range(days):

        if day < len(attractions):

            itinerary.append(
                "Explore " + attractions[day] +
                " and enjoy local food and sightseeing."
            )

        else:

            itinerary.append(
                "Enjoy local markets, photography, "
                "relaxation and sightseeing."
            )


    # SMART RECOMMENDATIONS

    recommendations = []

    if remaining_budget >= 0:

        recommendations.append(
            "Your estimated travel expenses "
            "are within your budget."
        )

    else:

        recommendations.append(
            "Your estimated expenses exceed your budget. "
            "Consider reducing the trip duration "
            "or choosing cheaper transportation."
        )

    if interest in destination_data[
        destination
    ]["interests"]:

        recommendations.append(
            destination +
            " matches your selected travel interest."
        )

    else:

        recommendations.append(
            "Explore activities related to your interests."
        )

    if travel_type == "Family":

        recommendations.append(
            "Choose family-friendly accommodation."
        )

    elif travel_type == "Solo":

        recommendations.append(
            "Share your travel schedule "
            "with a trusted person."
        )

    elif travel_type == "Friends":

        recommendations.append(
            "Share accommodation and transport expenses."
        )

    else:

        recommendations.append(
            "Choose comfortable accommodation "
            "and relaxing activities."
        )

    recommendations.append(
        "Check weather and road conditions "
        "before departure."
    )

    recommendations.append(
        "Trip duration represents days at the destination. "
        "Allow extra time for intercity travel."
    )

    recommendations.append(
        "All costs are sample estimates, not live prices. "
        "Confirm transport routes and actual fares before booking."
    )


    # AI TRAVEL SUGGESTIONS

    ai_plan = generate_ai_plan(
        destination,
        budget,
        days,
        travelers,
        interest,
        hotel,
        transport
    )


    # SAVE PLAN IN SQLITE DATABASE

    return save_plan(dict(

        name=name,

        departure=departure,

        destination=destination,

        budget=budget,

        travelers=travelers,

        days=days,

        interest=interest,

        hotel=hotel,

        transport=transport,

        travel_type=travel_type,

        total_cost=total_cost,

        remaining_budget=remaining_budget,

        hotel_cost=costs["hotel_cost"],

        food_cost=costs["food_cost"],

        activity_cost=costs["activity_cost"],

        transport_cost=costs["transport_cost"],

        miscellaneous_cost=costs["miscellaneous_cost"],

        hotel_recommendation=hotel_recommendation,

        transport_recommendation=costs[
            "transport_recommendation"
        ],

        attractions=attractions,

        itinerary=itinerary,

        recommendations=recommendations,

        ai_plan=ai_plan

    ))


# ==============================
# CONTACT FORM
# ==============================

@app.route("/send-message", methods=["POST"])
def send_message():

    name = request.form.get(
        "name", ""
    ).strip()

    email = request.form.get(
        "email", ""
    ).strip()

    subject = request.form.get(
        "subject", ""
    ).strip()

    message = request.form.get(
        "message", ""
    ).strip()

    if not all([
        name, email, subject, message
    ]):

        return "Please complete all fields.", 400

    file_path = (
        Path(__file__).parent / "messages.csv"
    )

    new_file = (
        not file_path.exists() or
        file_path.stat().st_size == 0
    )

    with open(
        file_path,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        if new_file:

            writer.writerow([
                "Name",
                "Email",
                "Subject",
                "Message"
            ])

        writer.writerow([
            name,
            email,
            subject,
            message
        ])

    return render_template(
        "contact.html",
        message="Thank you! Your message has been saved successfully."
    )


# ==============================
# RUN WEBSITE
# ==============================

if __name__ == "__main__":

    reset = "--reset-admin" in sys.argv

    setup_admin(reset)

    if reset:
        sys.exit(0)

    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False
    )