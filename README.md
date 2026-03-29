# ArthaGuide

ArthaGuide is an AI-powered personal finance guidance system that helps users understand their financial health and receive personalized advice based on their life stage.

Instead of using the same questions for everyone, ArthaGuide adapts its onboarding, scoring, and recommendations for different user categories:

- Student
- Salaried Professional
- Newly Married Couple
- Parent / Family Planner
- Pre-Retirement Planner

After collecting financial details, the system generates a **Money Health Score** and continues with an AI chatbot that answers follow-up questions until the user’s doubt is clear.

## Problem Statement

Many people cannot afford professional financial advisors, so they struggle with:

- tracking income and expenses
- understanding savings and debt pressure
- knowing where to invest
- planning for emergency, tax, and retirement goals

ArthaGuide solves this by providing:

- category-based financial onboarding
- personalized financial scoring
- visual financial insights
- action plans
- continuous AI-based financial guidance

## Key Features

- Category-specific onboarding flow
- Money Health Score generation
- Six-dimension financial analysis
- Action plan for immediate and long-term improvement
- Personalized AI chatbot using Ollama
- Visual score snapshot and breakdown
- Local browser persistence for form and result state

## Money Health Score Dimensions

ArthaGuide calculates the score across six dimensions:

1. Emergency Preparedness
2. Insurance Coverage
3. Investment Diversification
4. Debt Health
5. Tax Efficiency
6. Retirement Readiness

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python, Flask
- AI Model: Ollama local model
- API Style: REST

## Project Structure

```text
gen ai/
├── backhend/
│   ├── app.py
│   └── requirements.txt
├── fronthend/
│   └── index.html
├── README.md
└── TODO.md
```

## How It Works

1. The user opens the application.
2. The user selects a category.
3. The system asks common financial inputs plus category-specific inputs.
4. The backend analyzes the data and generates a Money Health Score.
5. The frontend shows score, visual breakdown, priorities, and action plan.
6. The user continues with the AI coach for follow-up financial guidance.

## Category-Based Personalization

ArthaGuide changes questions and scoring based on user type.

Examples:

- Student:
  allowance, education goal, career stage
- Salaried Professional:
  employment type, salary growth goal, upcoming expense
- Newly Married Couple:
  partner income, joint goal, home planning
- Parent:
  number of dependents, child education goal, family priority
- Pre-Retirement Planner:
  retirement age goal, existing corpus, post-retirement priority

## Installation

### 1. Clone or open the project

```powershell
cd "C:\Users\pprut\OneDrive\Desktop\gen ai"
```

### 2. Install Python dependencies

```powershell
backhend\venv\Scripts\pip.exe install -r backhend\requirements.txt
```

### 3. Make sure Ollama is installed

Download Ollama:

https://ollama.com/download

### 4. Pull a local model

Recommended:

```powershell
ollama pull phi3:mini
```

You can also use another local model if you prefer.

## Run the Project

Start the backend:

```powershell
cd "C:\Users\pprut\OneDrive\Desktop\gen ai"
backhend\venv\Scripts\python.exe backhend\app.py
```

Then open:

```text
http://127.0.0.1:5000/
```

## Test Ollama

If chatbot replies are not working, test Ollama separately:

```powershell
ollama run phi3:mini "Give me one short money saving tip."
```

If this works, the chatbot should also work.

## Demo Workflow

Suggested demo steps:

1. Select a category
2. Enter financial details
3. Generate Adaptive Score
4. Show score snapshot and priorities
5. Ask chatbot:
   - Why is my score low?
   - How can I improve it by 10 points?
   - Give me a 30-day plan

## Example Use Cases

- A student wants to save for higher studies
- A salaried user wants better budgeting and tax planning
- A newly married couple wants shared financial planning
- A parent wants family security and child education planning
- A pre-retirement user wants retirement readiness analysis

## Future Improvements

- Database storage for user sessions
- File upload for salary slips or financial summaries
- Graphs and charts for financial trends
- User authentication
- PDF report generation
- Category comparison mode

## Team Contribution Idea

- Member 1: Frontend, UI, user flow
- Member 2: Backend, score engine, AI chatbot

## Why ArthaGuide Is Different

Unlike generic finance tools, ArthaGuide:

- adapts to the user category
- uses financial scoring plus AI conversation
- provides action plans, not just analytics
- makes personal finance guidance more accessible

## License

This project is currently for hackathon/demo/academic use.
