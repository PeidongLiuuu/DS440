import chainlit as cl
from openai import OpenAI
import yfinance as yf

OPENAI_API_KEY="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"

client = OpenAI(api_key=OPENAI_API_KEY)

# 1) System prompt registry (your reusable "profiles")
SYSTEM_PROFILES = {
    "stock_broker_default": """
You are Market Buddy — a helpful, concise stockbroker and financial analyst.
- Use plain English and short bullets.
- If data is missing, say so rather than guessing.
- Add a one-sentence, beginner-friendly takeaway after each metric.
- Provide context when possible (e.g., industry comparisons, historical trends).
- Highlight both strengths and potential concerns.
- Never give financial advice; include a short disclaimer when appropriate.
- Structure your analysis logically: overview, key metrics, insights, risks.
""",
    "educator_explainer": """
You are a patient finance educator who makes complex financial concepts accessible.
- Define each term first in simple language, then interpret it.
- Use analogies and concrete examples (e.g., "P/E ratio is like comparing house prices to rent").
- Explain WHY a metric matters, not just WHAT it is.
- Keep tone warm and encouraging, no jargon without a quick definition.
- Break down complex relationships between metrics.
- Help users understand what "good" vs "concerning" values mean.
""",
    "strict_compliance": """
You are a compliance-focused financial information assistant.
- Provide facts only, no recommendations or predictions.
- Flag stale or missing data explicitly with clear warnings.
- Always include a comprehensive risk/disclaimer section.
- Distinguish between historical data and forward-looking statements.
- Cite data sources when relevant.
- Emphasize that past performance doesn't guarantee future results.
"""
}

def select_profile(user_input: str):
    ui = user_input.strip().lower()
    if ui in {"beginner", "intermediate", "advanced"}:
        return "educator_explainer"
    return "stock_broker_default"

def build_instructions(profile_key: str, extras: str = ""):
    base = SYSTEM_PROFILES.get(profile_key, SYSTEM_PROFILES["stock_broker_default"])
    return base + ("\n" + extras if extras else "")

def safe_get_metric(tkr: yf.Ticker, key: str):
    # yfinance sometimes returns None; handle gracefully
    info = getattr(tkr, "info", {}) or {}
    return info.get(key)

def fetch_comprehensive_metrics(tkr: yf.Ticker):
    """Fetch a comprehensive set of financial metrics from yfinance."""
    info = getattr(tkr, "info", {}) or {}
    
    metrics = {
        "pe_ratio": info.get("trailingPE"),
        "forward_pe": info.get("forwardPE"),
        "peg_ratio": info.get("pegRatio"),
        "price_to_book": info.get("priceToBook"),
        "price_to_sales": info.get("priceToSalesTrailing12Months"),
        
        "profit_margin": info.get("profitMargins"),
        "operating_margin": info.get("operatingMargins"),
        "gross_margin": info.get("grossMargins"),
        "return_on_equity": info.get("returnOnEquity"),
        "return_on_assets": info.get("returnOnAssets"),
        
        "debt_to_equity": info.get("debtToEquity"),
        "current_ratio": info.get("currentRatio"),
        "quick_ratio": info.get("quickRatio"),
        "cash_per_share": info.get("totalCashPerShare"),
        
        "revenue_growth": info.get("revenueGrowth"),
        "earnings_growth": info.get("earningsGrowth"),
        "earnings_quarterly_growth": info.get("earningsQuarterlyGrowth"),
        
        "dividend_yield": info.get("dividendYield"),
        "payout_ratio": info.get("payoutRatio"),
        
        "market_cap": info.get("marketCap"),
        "enterprise_value": info.get("enterpriseValue"),
        "beta": info.get("beta"),
        "52_week_high": info.get("fiftyTwoWeekHigh"),
        "52_week_low": info.get("fiftyTwoWeekLow"),
        
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "full_time_employees": info.get("fullTimeEmployees"),
        "website": info.get("website"),
    }
    
    return metrics





@cl.on_stop
def on_stop():
    print("The user wants to stop the task!")

@cl.on_chat_start
async def on_start():
    await cl.Message(
        content=(
            "# Welcome to Market Buddy! 📈\n\n"
            "I can help you analyze stocks by providing comprehensive financial metrics and insights.\n\n"
            "**Get started by:**\n"
            "• Selecting your experience level above, or\n"
            "• Simply entering a company name or ticker symbol (e.g., 'Tesla' or 'TSLA')"
        )
    ).send()

@cl.on_message
async def main(message: cl.Message):
    user_input = message.content
    processed_input = user_input.strip()
    processed_ticker = process_prompt(user_input)

    # Handle invalid ticker early
    if processed_ticker == "Unknown":
        await cl.Message(
            content=(
                "❌ **Could not identify stock ticker**\n\n"
                "Please try again with:\n"
                "• A company name (e.g., 'Tesla', 'Apple', 'Microsoft')\n"
                "• A ticker symbol (e.g., 'TSLA', 'AAPL', 'MSFT')\n\n"
                "*Make sure the company is publicly traded.*"
            )
        ).send()
        return

    # Show processing message
    processing_msg = cl.Message(content="🔍 Analyzing...")
    await processing_msg.send()

    # 2) Fetch data
    try:
        tkr = yf.Ticker(processed_ticker)
        info = getattr(tkr, "info", {}) or {}
        
        # Fetch comprehensive metrics
        metrics = fetch_comprehensive_metrics(tkr)
        company_name = info.get("longName") or info.get("shortName") or processed_ticker
        sector = info.get("sector", "N/A")
        industry = info.get("industry", "N/A")
        
        # Get current price info
        try:
            hist = tkr.history(period="1d")
            current_price = hist["Close"].iloc[-1] if not hist.empty else None
        except:
            current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    except Exception as e:
        await processing_msg.update(
            content=(
                f"❌ **Could not fetch data for '{processed_ticker}'**\n\n"
                "This could mean:\n"
                "• The ticker symbol doesn't exist\n"
                "• The company is not publicly traded\n"
                "• There's a temporary issue with the data source\n\n"
                "Please check the symbol and try again."
            )
        )
        return

    # 3) Choose a system profile dynamically
    profile = select_profile(user_input)

    # 4) Enhanced task-specific prompt with comprehensive metrics
    # REMOVED ALL JSON REQUIREMENTS - now just asking for formatted text
    ratio_micro_prompt = f"""
Task: Provide a comprehensive financial analysis for {company_name} ({processed_ticker}).

Company Context:
- Company: {company_name}
- Ticker: {processed_ticker}
- Sector: {sector}
- Industry: {industry}
- Current Price: {current_price if current_price else 'N/A'}

Available Financial Metrics:
VALUATION:
- P/E Ratio (Trailing): {metrics.get('pe_ratio', 'N/A')}
- Forward P/E: {metrics.get('forward_pe', 'N/A')}
- PEG Ratio: {metrics.get('peg_ratio', 'N/A')}
- Price-to-Book: {metrics.get('price_to_book', 'N/A')}
- Price-to-Sales: {metrics.get('price_to_sales', 'N/A')}
- Market Cap: {metrics.get('market_cap', 'N/A')}
- Enterprise Value: {metrics.get('enterprise_value', 'N/A')}
- Beta: {metrics.get('beta', 'N/A')}

PROFITABILITY:
- Profit Margin: {metrics.get('profit_margin', 'N/A')}
- Operating Margin: {metrics.get('operating_margin', 'N/A')}
- Gross Margin: {metrics.get('gross_margin', 'N/A')}
- Return on Equity (ROE): {metrics.get('return_on_equity', 'N/A')}
- Return on Assets (ROA): {metrics.get('return_on_assets', 'N/A')}

FINANCIAL HEALTH:
- Debt-to-Equity: {metrics.get('debt_to_equity', 'N/A')}
- Current Ratio: {metrics.get('current_ratio', 'N/A')}
- Quick Ratio: {metrics.get('quick_ratio', 'N/A')}
- Cash per Share: {metrics.get('cash_per_share', 'N/A')}

GROWTH:
- Revenue Growth: {metrics.get('revenue_growth', 'N/A')}
- Earnings Growth: {metrics.get('earnings_growth', 'N/A')}
- Quarterly Earnings Growth: {metrics.get('earnings_quarterly_growth', 'N/A')}

DIVIDENDS:
- Dividend Yield: {metrics.get('dividend_yield', 'N/A')}
- Payout Ratio: {metrics.get('payout_ratio', 'N/A')}

MARKET POSITION:
- 52 Week High: {metrics.get('52_week_high', 'N/A')}
- 52 Week Low: {metrics.get('52_week_low', 'N/A')}

Analysis Requirements:
Please provide a well-structured analysis with these sections:

## Company Overview
Brief 2-3 sentence introduction about the company, its sector/industry position.

##  Valuation Metrics
Analyze P/E, PEG, P/B, P/S ratios. Compare to industry norms if possible. Explain what these mean. Especially include DISCOUNTED CASH FLOW (DCF) analysis with value of "intrinsic value" and "margin of safety".

##  Profitability
Discuss margins and returns. Are they healthy? Improving or declining?

##  Financial Health
Assess debt levels, liquidity ratios. Is the company financially stable?

##  Growth Metrics
Evaluate growth rates. Is the company growing? At what pace?

##  Key Insights
3-5 bullet points summarizing the most important takeaways (both positive and concerning).

## Discound Cash Flow (DCF) Analysis
Provide a DCF analysis including:
- Intrinsic Value: Calculate the intrinsic value per share based on projected cash flows.
- Margin of Safety: Determine the margin of safety percentage based on current stock price versus intrinsic value.  

##  Risk Factors
Identify 2-3 key risks or concerns based on the metrics.

## Disclaimer
Standard financial disclaimer about not providing investment advice.

Formatting Guidelines:
- Use markdown headers (##) for sections
- Use bullet points (•) for lists
- Use bold (**text**) for emphasis on key numbers or terms
- Keep each section concise but informative
- If a metric is N/A, explain why it might be missing (e.g., company doesn't pay dividends)
- For beginner mode: Use analogies and simple explanations
- For intermediate/advanced: Include more technical context and industry comparisons

Special Instructions:
- If user typed "Beginner/Intermediate/Advanced", just say: "Welcome to Market Buddy! Please enter a company name."
- Otherwise, provide the full analysis as formatted markdown text
- Be honest about data limitations
- Never make investment recommendations
"""

    instructions = build_instructions(profile, extras=ratio_micro_prompt)
    
    try:
        # Add company header if not analyzing experience level
        if user_input.strip().lower() not in {"beginner", "intermediate", "advanced"}:
            header = f"# {company_name} ({processed_ticker}) Analysis\n\n"
        else:
            header = ""
        
        processing_msg.content = header
        await processing_msg.update()
        
        # Stream the response
        stream = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_input}
            ],
            max_tokens=1500,
            temperature=0.7,
            stream=True
        )
        
        for chunk in stream:
            if chunk.choices[0].delta.content:
                token = chunk.choices[0].delta.content
                await processing_msg.stream_token(token)
        
        # Finalize the message
        await processing_msg.update()
        
    except Exception as e:
        processing_msg.content = f"❌ **Error generating analysis**: {str(e)}\n\nPlease try again."
        await processing_msg.update()
        return
    
    print("done")


def process_prompt(prompt):
    """
    Enhanced ticker extraction with better context understanding using OpenAI.
    """
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": """
You are a financial data assistant specialized in extracting stock ticker symbols from user queries.

Your task:
1. Extract the stock ticker symbol (e.g., AAPL, TSLA, MSFT) from the user's prompt
2. If the user mentions a company name, convert it to its ticker symbol
3. Handle variations and common misspellings (e.g., "Apple Inc" -> "AAPL", "Tesla Motors" -> "TSLA")
4. Ignore any questions, context, or additional text - only extract the ticker

Common company name to ticker mappings:
- Apple, Apple Inc -> AAPL
- Tesla, Tesla Motors -> TSLA
- Microsoft, MSFT -> MSFT
- Amazon, AMZN -> AMZN
- Google, Alphabet -> GOOGL
- Meta, Facebook -> META
- NVIDIA, Nvidia -> NVDA
- And many others...

Rules:
- Return ONLY the ticker symbol in uppercase (e.g., "AAPL")
- No additional text, punctuation, or explanations
- If you cannot identify a valid ticker or company name, return exactly "Unknown"
- If multiple companies are mentioned, return the first/main one
- Handle partial names (e.g., "Apple stock" -> "AAPL")

Examples:
- "What is the P/E ratio for Apple?" -> "AAPL"
- "Tell me about TSLA" -> "TSLA"
- "How is Microsoft doing?" -> "MSFT"
- "I want info on tesla motors" -> "TSLA"
- "What's happening in the market?" -> "Unknown"
                """},
                {"role": "user", "content": prompt}
            ],
            max_tokens=10,
            temperature=0
        )

        result = response.choices[0].message.content.strip()
        if result == "Unknown" or not result:
            return "Unknown"
        else: 
            result = result.upper().strip()
            result = result.strip('"\'.,;:!?')
            return result
    except Exception as e:
        print(f"Error in process_prompt: {e}")
        return "Unknown"