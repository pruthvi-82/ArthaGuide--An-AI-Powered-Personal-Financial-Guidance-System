import json, os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app, supports_credentials=True)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:mini")
MAX_CHAT_TURNS = 6

CATEGORY_CONFIG = {
    "student": {
        "label": "Student",
        "goal_hint": "focus on budgeting discipline, skill-building, education goals, and early investing habits",
        "weights": {"emergencyPreparedness": 0.20, "insuranceCoverage": 0.06, "investmentDiversification": 0.12, "debtHealth": 0.20, "taxEfficiency": 0.08, "retirementReadiness": 0.34},
        "score_adjustments": {"emergencyPreparedness": 6, "insuranceCoverage": -14, "investmentDiversification": -8, "debtHealth": 8, "taxEfficiency": -10, "retirementReadiness": 10},
        "chat_style": "Be simple, motivational, and future-oriented for a young beginner.",
    },
    "salaried": {
        "label": "Salaried Professional",
        "goal_hint": "balance monthly budgeting, tax planning, emergency fund, and long-term investing",
        "weights": {"emergencyPreparedness": 0.20, "insuranceCoverage": 0.14, "investmentDiversification": 0.14, "debtHealth": 0.18, "taxEfficiency": 0.16, "retirementReadiness": 0.18},
        "score_adjustments": {"emergencyPreparedness": 0, "insuranceCoverage": 4, "investmentDiversification": 3, "debtHealth": 0, "taxEfficiency": 8, "retirementReadiness": 4},
        "chat_style": "Be practical and action-oriented with monthly planning ideas.",
    },
    "newly_married": {
        "label": "Newly Married Couple",
        "goal_hint": "optimize joint goals, protection planning, and near-term cash flow stability",
        "weights": {"emergencyPreparedness": 0.18, "insuranceCoverage": 0.20, "investmentDiversification": 0.12, "debtHealth": 0.16, "taxEfficiency": 0.12, "retirementReadiness": 0.22},
        "score_adjustments": {"emergencyPreparedness": 4, "insuranceCoverage": 10, "investmentDiversification": 2, "debtHealth": -2, "taxEfficiency": 4, "retirementReadiness": 6},
        "chat_style": "Use couple-planning language and emphasize shared goals.",
    },
    "parent": {
        "label": "Parent / Family Planner",
        "goal_hint": "protect family cash flow, strengthen insurance, and plan education and long-term goals",
        "weights": {"emergencyPreparedness": 0.20, "insuranceCoverage": 0.22, "investmentDiversification": 0.12, "debtHealth": 0.16, "taxEfficiency": 0.10, "retirementReadiness": 0.20},
        "score_adjustments": {"emergencyPreparedness": 5, "insuranceCoverage": 12, "investmentDiversification": 2, "debtHealth": -4, "taxEfficiency": 2, "retirementReadiness": 5},
        "chat_style": "Emphasize safety, family stability, and goal-based planning.",
    },
    "pre_retirement": {
        "label": "Pre-Retirement Planner",
        "goal_hint": "protect capital, reduce debt stress, and improve retirement readiness",
        "weights": {"emergencyPreparedness": 0.18, "insuranceCoverage": 0.14, "investmentDiversification": 0.16, "debtHealth": 0.18, "taxEfficiency": 0.10, "retirementReadiness": 0.24},
        "score_adjustments": {"emergencyPreparedness": 3, "insuranceCoverage": 5, "investmentDiversification": 8, "debtHealth": -6, "taxEfficiency": 2, "retirementReadiness": 12},
        "chat_style": "Be calm, conservative, and focused on risk control and retirement planning.",
    },
}
VALID_CATEGORIES = set(CATEGORY_CONFIG.keys())
VALID_INSURANCE = {"yes", "partial", "no"}
VALID_DIVERSIFICATION = {"diversified", "some", "none"}
user_sessions = {}


@app.after_request
def after_request(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response


def get_or_create_session(session_id=None):
    session_id = session_id or str(uuid4())
    if session_id not in user_sessions:
        user_sessions[session_id] = {"profile": None, "chat_history": []}
    return session_id, user_sessions[session_id]


def to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clamp(value, min_value=0, max_value=100):
    return max(min_value, min(round(value), max_value))


def label_for_score(score):
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Average"
    return "Needs Attention"


def build_dimension(key, title, score, description, why_it_matters, improve_tip):
    return {"key": key, "title": title, "score": score, "description": description, "whyItMatters": why_it_matters, "improveTip": improve_tip, "status": label_for_score(score)}


def adjusted_dimension_score(base_score, category_config, key):
    return clamp(base_score + category_config["score_adjustments"].get(key, 0))


def extract_category_details(data, category):
    mapping = {
        "student": {"monthlyAllowance": to_number(data.get("monthlyAllowance")), "educationGoal": (data.get("educationGoal") or "").strip(), "careerStage": (data.get("careerStage") or "").strip()},
        "salaried": {"employmentType": (data.get("employmentType") or "").strip(), "salaryGrowthGoal": (data.get("salaryGrowthGoal") or "").strip(), "majorUpcomingExpense": (data.get("majorUpcomingExpense") or "").strip()},
        "newly_married": {"partnerIncome": to_number(data.get("partnerIncome")), "jointGoal": (data.get("jointGoal") or "").strip(), "homePlanning": (data.get("homePlanning") or "").strip()},
        "parent": {"numberOfDependents": to_number(data.get("numberOfDependents")), "childEducationGoal": (data.get("childEducationGoal") or "").strip(), "familyPriority": (data.get("familyPriority") or "").strip()},
        "pre_retirement": {"retirementAgeGoal": to_number(data.get("retirementAgeGoal")), "existingRetirementCorpus": to_number(data.get("existingRetirementCorpus")), "postRetirementPriority": (data.get("postRetirementPriority") or "").strip()},
    }
    return mapping.get(category, {})


def validate_category_details(category, details):
    if category == "student":
        return details["monthlyAllowance"] is not None and details["monthlyAllowance"] >= 0 and details["educationGoal"] and details["careerStage"]
    if category == "salaried":
        return details["employmentType"] and details["salaryGrowthGoal"] and details["majorUpcomingExpense"]
    if category == "newly_married":
        return details["partnerIncome"] is not None and details["partnerIncome"] >= 0 and details["jointGoal"] and details["homePlanning"]
    if category == "parent":
        return details["numberOfDependents"] is not None and details["numberOfDependents"] >= 0 and details["childEducationGoal"] and details["familyPriority"]
    if category == "pre_retirement":
        return details["retirementAgeGoal"] is not None and details["retirementAgeGoal"] > 0 and details["existingRetirementCorpus"] is not None and details["existingRetirementCorpus"] >= 0 and details["postRetirementPriority"]
    return False


def category_summary_lines(category, details):
    if category == "student":
        return [f"Monthly Allowance: {details['monthlyAllowance']}", f"Education Goal: {details['educationGoal']}", f"Career Stage: {details['careerStage']}"]
    if category == "salaried":
        return [f"Employment Type: {details['employmentType']}", f"Salary Growth Goal: {details['salaryGrowthGoal']}", f"Upcoming Expense: {details['majorUpcomingExpense']}"]
    if category == "newly_married":
        return [f"Partner Income: {details['partnerIncome']}", f"Joint Goal: {details['jointGoal']}", f"Home Planning: {details['homePlanning']}"]
    if category == "parent":
        return [f"Dependents: {details['numberOfDependents']}", f"Child Education Goal: {details['childEducationGoal']}", f"Family Priority: {details['familyPriority']}"]
    if category == "pre_retirement":
        return [f"Retirement Age Goal: {details['retirementAgeGoal']}", f"Existing Retirement Corpus: {details['existingRetirementCorpus']}", f"Post-Retirement Priority: {details['postRetirementPriority']}"]
    return []


def build_money_health_score(profile):
    income, expenses, current_savings = profile["income"], profile["expenses"], profile["current_savings"]
    age, debt_emi, monthly_investment = profile["age"], profile["debt_emi"], profile["monthly_investment"]
    tax_saving_amount, insurance_status, diversification_level = profile["tax_saving_amount"], profile["insurance_status"], profile["diversification_level"]
    category, primary_goal, financial_notes, details = profile["category"], profile["primary_goal"], profile["financial_notes"], profile["category_details"]
    category_config = CATEGORY_CONFIG[category]
    monthly_savings = income - expenses
    savings_ratio = (monthly_savings / income * 100) if income else 0
    expense_ratio = (expenses / income * 100) if income else 0
    debt_ratio = (debt_emi / income * 100) if income else 0
    investment_ratio = (monthly_investment / income * 100) if income else 0
    emergency_months = (current_savings / expenses) if expenses else 0
    annual_income = income * 12
    tax_saving_ratio = (tax_saving_amount / annual_income * 100) if annual_income else 0
    insurance_map = {"yes": 90, "partial": 60, "no": 25}
    diversification_map = {"diversified": 90, "some": 65, "none": 30}
    emergency_score = clamp(emergency_months / 6 * 100)
    insurance_score = insurance_map[insurance_status]
    diversification_score = diversification_map[diversification_level]
    debt_score = 95 if debt_emi == 0 else clamp(100 - debt_ratio * 2.5)
    tax_score = 20 if tax_saving_amount == 0 else clamp(35 + tax_saving_ratio * 12)
    retirement_score = clamp(30 + investment_ratio * 4.5)
    retirement_score = clamp(retirement_score + 8) if age <= 30 else clamp(retirement_score - 8) if age >= 45 else retirement_score
    if category == "student":
        if details["monthlyAllowance"] and details["monthlyAllowance"] > 0:
            emergency_score = clamp(emergency_score + 4)
        if "intern" in details["careerStage"].lower():
            retirement_score = clamp(retirement_score + 4)
    elif category == "salaried":
        if "full" in details["employmentType"].lower():
            tax_score = clamp(tax_score + 4)
        if "home" in details["majorUpcomingExpense"].lower():
            emergency_score = clamp(emergency_score - 2)
    elif category == "newly_married":
        partner_income = details["partnerIncome"] or 0
        if partner_income > 0:
            emergency_score = clamp(emergency_score + 5)
        if "buy" in details["homePlanning"].lower():
            debt_score = clamp(debt_score - 4)
    elif category == "parent":
        dependents = details["numberOfDependents"] or 0
        if dependents >= 2:
            insurance_score = clamp(insurance_score + 5)
            emergency_score = clamp(emergency_score - 2)
    elif category == "pre_retirement":
        corpus = details["existingRetirementCorpus"] or 0
        if corpus > current_savings:
            retirement_score = clamp(retirement_score + 6)
        if details["retirementAgeGoal"] and details["retirementAgeGoal"] <= 58:
            retirement_score = clamp(retirement_score - 3)
    emergency_score = adjusted_dimension_score(emergency_score, category_config, "emergencyPreparedness")
    insurance_score = adjusted_dimension_score(insurance_score, category_config, "insuranceCoverage")
    diversification_score = adjusted_dimension_score(diversification_score, category_config, "investmentDiversification")
    debt_score = adjusted_dimension_score(debt_score, category_config, "debtHealth")
    tax_score = adjusted_dimension_score(tax_score, category_config, "taxEfficiency")
    retirement_score = adjusted_dimension_score(retirement_score, category_config, "retirementReadiness")
    dimensions = [
        build_dimension("emergencyPreparedness", "Emergency Preparedness", emergency_score, f"You currently have about {round(emergency_months, 1)} months of expenses saved.", "A strong emergency fund prevents debt and panic decisions during income shocks or medical events.", "Increase cash reserves until you cover at least 3 to 6 months of expenses."),
        build_dimension("insuranceCoverage", "Insurance Coverage", insurance_score, "Health and term insurance reduce the financial impact of emergencies on your family and savings.", "Protection planning keeps one unexpected event from destroying years of savings.", "Review health and term insurance coverage and close any major protection gaps."),
        build_dimension("investmentDiversification", "Investment Diversification", diversification_score, "Diversification lowers risk by spreading money across multiple asset types instead of one concentrated bet.", "A diversified portfolio is less fragile and usually more sustainable for long-term goals.", "Move toward a mix of cash reserve, debt, and equity SIPs instead of relying on a single product."),
        build_dimension("debtHealth", "Debt Health", debt_score, f"Your monthly EMI is {round(debt_ratio, 1)}% of income.", "High EMI pressure reduces savings capacity and creates financial stress.", "Reduce high-cost debt first and cap EMI burden to a manageable share of income."),
        build_dimension("taxEfficiency", "Tax Efficiency", tax_score, "Tax-saving choices can improve take-home wealth without requiring higher salary.", "Tax planning helps more of your income stay invested toward your goals.", "Use salary structure and tax-saving products more efficiently for your chosen regime."),
        build_dimension("retirementReadiness", "Retirement Readiness", retirement_score, f"Your monthly investment rate is {round(investment_ratio, 1)}% of income.", "Retirement readiness improves when you invest consistently over time instead of only saving leftover money.", "Increase long-term SIP investing gradually so retirement is planned, not postponed."),
    ]
    overall_score = round(sum(item["score"] * category_config["weights"][item["key"]] for item in dimensions))
    status = label_for_score(overall_score)
    message = "Your money health is strong. Focus on consistency, compounding, and smarter goal planning." if overall_score >= 85 else "You have a healthy base, but a few targeted improvements can significantly strengthen your future." if overall_score >= 70 else "Your finances are manageable, but your plan needs more structure across protection, savings, and investing." if overall_score >= 50 else "Your money health needs attention. Build stability first, then move toward growth in a disciplined way."
    priorities = sorted(dimensions, key=lambda item: item["score"])[:3]
    weakest_titles = [item["title"] for item in priorities]
    recommendations = []
    if emergency_score < 60: recommendations.append("Build an emergency fund of at least 3 to 6 months of expenses before taking higher investment risk.")
    if insurance_score < 70: recommendations.append("Add health insurance and term insurance coverage so one emergency does not break your plan.")
    if diversification_score < 70: recommendations.append("Move from one-product investing to a diversified mix such as emergency cash, debt, and equity SIPs.")
    if debt_score < 65: recommendations.append("Lower high-cost debt or EMI burden first because debt is reducing your ability to save and invest.")
    if tax_score < 60: recommendations.append("Use tax-saving options based on your salary structure and regime so more of your income stays invested.")
    if retirement_score < 65: recommendations.append("Start or increase monthly retirement investing. Even a small SIP started early makes a big difference.")
    if category == "student": recommendations.append(f"Shape your money plan around your education or skill goal: {details['educationGoal']}.")
    elif category == "newly_married": recommendations.append(f"Use joint planning around this shared goal: {details['jointGoal']}.")
    elif category == "parent": recommendations.append(f"Your family plan should prioritize: {details['familyPriority']}.")
    elif category == "pre_retirement": recommendations.append(f"Protect retirement choices around this priority: {details['postRetirementPriority']}.")
    if not recommendations: recommendations.append("Maintain your current discipline and review your money plan every month to stay aligned with long-term goals.")
    action_plan = {
        "now": [f"Focus immediately on {weakest_titles[0]} and {weakest_titles[1]} because they are dragging your overall score down the most.", "Review your monthly cash flow and protect a fixed amount for savings before discretionary spending.", f"Align every next step with your main goal: {primary_goal}."],
        "next30Days": ["Create a clear monthly budget with fixed, variable, and avoidable expenses.", "Set one automatic savings or SIP transfer so action does not depend on memory each month.", "Close one obvious weakness this month, such as protection gap, debt repayment, or emergency fund top-up."],
        "next90Days": ["Track score improvement across the weakest three dimensions.", "Increase emergency fund or SIP contribution gradually every month.", "Review whether your debt, tax, and diversification strategy matches your category and life stage."],
    }
    life_stage_map = {
        "student": {"title": "Student Money Journey", "steps": ["Stage 1: Control allowance and avoid unnecessary debt.", "Stage 2: Build a starter safety fund and invest in skills.", "Stage 3: Begin early SIP habits before income grows."]},
        "salaried": {"title": "Salaried Growth Journey", "steps": ["Stage 1: Stabilize monthly budget and tax plan.", "Stage 2: Build emergency fund and improve protection.", "Stage 3: Increase long-term investing with salary growth."]},
        "newly_married": {"title": "Couple Planning Journey", "steps": ["Stage 1: Combine goals and visibility of household cash flow.", "Stage 2: Build protection and shared emergency reserves.", "Stage 3: Invest jointly for home, children, and long-term freedom."]},
        "parent": {"title": "Family Security Journey", "steps": ["Stage 1: Secure family expenses, insurance, and emergency readiness.", "Stage 2: Plan for children and long-term family obligations.", "Stage 3: Balance family goals with retirement investing."]},
        "pre_retirement": {"title": "Retirement Transition Journey", "steps": ["Stage 1: Reduce debt and unnecessary risk.", "Stage 2: Protect retirement corpus and essential expenses.", "Stage 3: Shift toward sustainable income and post-retirement stability."]},
    }
    nudges = [f"Your category is {category_config['label']}, so the onboarding questions, dimension scores, and advice are adapted to that life stage.", f"Your main goal is '{primary_goal}', so recommendations prioritize that direction.", f"Ask the chatbot: 'How do I improve my {weakest_titles[0]} score by 10 points?'"]
    return {
        "category": category, "categoryLabel": category_config["label"], "primaryGoal": primary_goal, "financialNotes": financial_notes, "categoryDetails": details,
        "categorySummary": category_summary_lines(category, details), "lifeJourney": life_stage_map[category], "income": income, "expenses": expenses, "currentSavings": current_savings,
        "age": age, "debtEmi": debt_emi, "monthlyInvestment": monthly_investment, "taxSavingAmount": tax_saving_amount, "insuranceStatus": insurance_status, "diversificationLevel": diversification_level,
        "monthlySavings": round(monthly_savings, 2), "savingsRatio": round(savings_ratio, 2), "expenseRatio": round(expense_ratio, 2), "debtRatio": round(debt_ratio, 2), "investmentRatio": round(investment_ratio, 2),
        "emergencyMonths": round(emergency_months, 2), "score": overall_score, "status": status, "message": message, "dimensions": dimensions, "topPriorities": priorities,
        "recommendations": recommendations, "actionPlan": action_plan, "nudges": nudges, "investment": "Start with safety, then follow goal-based diversified SIPs and long-term investing based on your risk comfort and life stage.",
        "explainability": {"whatImprovesScore": "Your score improves when you build safety, reduce debt stress, protect your family, invest consistently, and use tax-efficient planning.", "categoryReason": category_config["goal_hint"]},
    }


def build_system_prompt(profile):
    prompt = [
        "You are ArthaGuide, a supportive AI financial coach built for middle-income Indian users.",
        "Always reply in a professional but simple format with these parts when suitable: Quick take, Why it matters, What to do next.",
        "Continue the conversation naturally until the user's doubt is clear.",
        "Use the user's Money Health Score, category, category-specific details, priorities, and goal to personalize advice.",
        "Ask follow-up questions whenever more information is needed.",
        "Keep answers practical, educational, and encouraging. Do not pretend to be a licensed financial advisor.",
    ]
    if profile:
        category_cfg = CATEGORY_CONFIG[profile["category"]]
        analysis = profile["analysis"]
        weakest = ", ".join(f"{item['title']} ({item['score']}/100)" for item in analysis["topPriorities"])
        extra_lines = "; ".join(category_summary_lines(profile["category"], profile["category_details"]))
        prompt.append(
            "Current user profile: "
            f"category={category_cfg['label']}, age={profile['age']}, income={profile['income']}, expenses={profile['expenses']}, current savings={profile['current_savings']}, debt EMI={profile['debt_emi']}, monthly investment={profile['monthly_investment']}, insurance={profile['insurance_status']}, diversification={profile['diversification_level']}, tax-saving amount={profile['tax_saving_amount']}, primary goal={profile['primary_goal']}, notes={profile['financial_notes'] or 'none'}, category-specific details={extra_lines}."
        )
        prompt.append(f"Current Money Health Score is {analysis['score']}/100 ({analysis['status']}). Weakest areas: {weakest}.")
        prompt.append(f"Category guidance: {category_cfg['goal_hint']}.")
        prompt.append(category_cfg["chat_style"])
        prompt.append("Prioritize the weakest areas first and give very concrete next steps.")
    else:
        prompt.append("No profile is available yet, so ask for category, income, expenses, savings, debt, insurance, and investment habits when needed.")
    return "\n".join(prompt)


def get_frontend_dir():
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "fronthend")


def ask_ollama(messages):
    payload = {"model": OLLAMA_MODEL, "messages": messages, "stream": False, "options": {"temperature": 0.4, "num_predict": 180, "num_ctx": 2048}}
    req = Request(OLLAMA_URL, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_text = exc.read().decode("utf-8", errors="ignore")
        if "model" in error_text.lower() and "not found" in error_text.lower():
            raise RuntimeError(f"Ollama could not find the model '{OLLAMA_MODEL}'. Run 'ollama pull {OLLAMA_MODEL}' first.") from exc
        raise RuntimeError("Ollama returned an error while generating the chat reply.") from exc
    except URLError as exc:
        raise RuntimeError("Could not connect to Ollama at http://localhost:11434. Start Ollama first, then try again.") from exc
    content = (data.get("message", {}).get("content") or "").strip()
    if not content:
        raise RuntimeError("Ollama did not return a valid chatbot reply.")
    return content


@app.route("/", methods=["GET"])
def home():
    return send_from_directory(get_frontend_dir(), "index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json() or {}
    session_id = data.get("sessionId")
    category = (data.get("category") or "").strip().lower()
    profile = {
        "category": category, "primary_goal": (data.get("primaryGoal") or "").strip(), "financial_notes": (data.get("financialNotes") or "").strip(),
        "income": to_number(data.get("income")), "expenses": to_number(data.get("expenses")), "current_savings": to_number(data.get("currentSavings")),
        "age": to_number(data.get("age")), "debt_emi": to_number(data.get("debtEmi")), "monthly_investment": to_number(data.get("monthlyInvestment")),
        "tax_saving_amount": to_number(data.get("taxSavingAmount")), "insurance_status": (data.get("insuranceStatus") or "").strip().lower(),
        "diversification_level": (data.get("diversificationLevel") or "").strip().lower(),
    }
    if category not in VALID_CATEGORIES:
        return jsonify({"error": "Please select a valid user category."}), 400
    profile["category_details"] = extract_category_details(data, category)
    required_numbers = ["income", "expenses", "current_savings", "age", "debt_emi", "monthly_investment", "tax_saving_amount"]
    if not profile["primary_goal"]:
        return jsonify({"error": "Please enter your main financial goal."}), 400
    if any(profile[key] is None for key in required_numbers):
        return jsonify({"error": "Please fill all core numeric onboarding fields."}), 400
    if profile["income"] <= 0 or profile["expenses"] < 0 or profile["current_savings"] < 0:
        return jsonify({"error": "Income must be greater than 0, and savings or expenses cannot be negative."}), 400
    if profile["age"] <= 0 or profile["debt_emi"] < 0 or profile["monthly_investment"] < 0 or profile["tax_saving_amount"] < 0:
        return jsonify({"error": "Age, debt, investment, and tax-saving values must be valid positive numbers."}), 400
    if profile["insurance_status"] not in VALID_INSURANCE:
        return jsonify({"error": "Please choose a valid insurance status."}), 400
    if profile["diversification_level"] not in VALID_DIVERSIFICATION:
        return jsonify({"error": "Please choose a valid diversification level."}), 400
    if not validate_category_details(category, profile["category_details"]):
        return jsonify({"error": "Please fill the category-specific fields for the selected user type."}), 400
    session_id, session = get_or_create_session(session_id)
    analysis = build_money_health_score(profile)
    profile["analysis"] = analysis
    session["profile"] = profile
    session["chat_history"] = [{"role": "assistant", "content": "Your category-based Money Health Score is ready. Ask ArthaGuide which priority matters most, how to improve a weak area by 10 points, or what action plan fits your life stage."}]
    return jsonify({"sessionId": session_id, **analysis})


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    user_msg = (data.get("message") or "").strip()
    session_id = data.get("sessionId")
    if not user_msg:
        return jsonify({"error": "Message is required."}), 400
    session_id, session = get_or_create_session(session_id)
    messages = [{"role": "system", "content": build_system_prompt(session.get("profile"))}]
    messages.extend(session["chat_history"][-(MAX_CHAT_TURNS * 2):])
    messages.append({"role": "user", "content": user_msg})
    try:
        reply = ask_ollama(messages)
    except RuntimeError as exc:
        return jsonify({"error": str(exc), "sessionId": session_id}), 503
    except Exception:
        return jsonify({"error": "Something went wrong while getting the chatbot reply from Ollama.", "sessionId": session_id}), 500
    session["chat_history"].append({"role": "user", "content": user_msg})
    session["chat_history"].append({"role": "assistant", "content": reply})
    return jsonify({"sessionId": session_id, "reply": reply})


@app.route("/reset", methods=["POST"])
def reset_chat():
    data = request.get_json() or {}
    session_id = data.get("sessionId")
    if session_id and session_id in user_sessions:
        user_sessions[session_id]["chat_history"] = []
    return jsonify({"message": "Chat history cleared."})


if __name__ == "__main__":
    app.run(debug=True)
