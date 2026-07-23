import sys
import io
import time
import re
import math
import xml.etree.ElementTree as ET

# ==========================================
# MODULE 0: DEPENDENCY CHECKER
# ==========================================
REQUIRED_PACKAGES = {
    "requests": "requests",
    "yfinance": "yfinance",
    "bs4": "beautifulsoup4",
    "pandas": "pandas",
    "InquirerPy": "InquirerPy",
    "rich": "rich"
}

missing_packages = []
for module_name, pip_name in REQUIRED_PACKAGES.items():
    try:
        __import__(module_name)
    except ImportError:
        missing_packages.append(pip_name)

if missing_packages:
    print("\n" + "="*60)
    print(" 🚨 MISSING LIBRARIES DETECTED")
    print("="*60)
    print("The following packages are missing on your system:")
    for pkg in missing_packages:
        print(f"  - {pkg}")
    print("\nCopy and paste the following command into your terminal:")
    print(f"\n    pip install {' '.join(missing_packages)}\n")
    print("="*60 + "\n")
    sys.exit(1)

import requests
import yfinance as yf
import pandas as pd
from bs4 import BeautifulSoup
from InquirerPy import inquirer
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def clean_txt(raw_text):
    """Sanitize scraped text to remove internal newlines, tabs, and excess spaces."""
    if not raw_text:
        return ""
    return " ".join(raw_text.split())

def sanitize_scraped_description(raw_text):
    """Strips out website UI noise, price tickers, citation markers, and export buttons from scraped text."""
    if not raw_text or raw_text == "N/A":
        return "N/A"
    
    text = re.sub(r'\[\d+\]', '', raw_text)
    noise_phrases = [
        'Export to Excel', 'Follow', 'Read More', 'Add ratio to table', 
        'Edit ratios', 'close price', 'BSE:', 'NSE:'
    ]
    for noise in noise_phrases:
        text = text.replace(noise, '')
    
    text = re.sub(r'₹\s*[\d\.\,]+\s*[\-\+]?[\d\.]+\s*%?', '', text)
    text = re.sub(r'\d{1,2}\s+[A-Za-z]{3}\s*[\-\w]*', '', text)
    return " ".join(text.split())

def normalize_company_name(name):
    """Normalize company name to assist exchange symbol cross-referencing."""
    if not name:
        return ""
    s = name.lower()
    s = s.replace('&', 'and')
    s = re.sub(r'\b(ltd|limited|co|company|corp|corporation|inc)\b', '', s)
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

def display_startup_banner():
    console.clear()
    console.print()
    console.print("[bold bright_cyan]🚀 INDIAN STOCK ANALYZER CLI EDITION (NSE/BSE EXCLUSIVE)[/bold bright_cyan]")
    console.print("[dim]Created by SecurityBong A.K.A Rahul[/dim]")
    console.print()

# ==========================================
# MODULE 1: EXCLUSIVELY INDIAN MARKET HYBRID SEARCH
# ==========================================

def search_and_select_stock():
    display_startup_banner()
    
    try:
        query = console.input("[bold cyan]🔍 Enter Indian stock name or symbol (e.g., 'tata'): [/bold cyan]").strip()
    except (KeyboardInterrupt, EOFError):
        console.print("\n[bold green]Goodbye![/bold green]")
        sys.exit(0)

    if not query:
        return None, None

    combined_choices = {} 
    seen_symbols = set()
    seen_normalized_names = set()
    screener_hit_limit = False

    # 1. Query Screener.in API
    search_url = f"https://www.screener.in/api/company/search/?q={requests.utils.quote(query)}"
    try:
        time.sleep(0.3)
        res = requests.get(search_url, headers=HEADERS, timeout=5)
        if res.status_code == 200:
            items = res.json()
            if len(items) >= 8:
                screener_hit_limit = True
            for item in items:
                name = clean_txt(item.get("name", ""))
                url = item.get("url", "")
                parts = [p for p in url.split("/") if p]
                if len(parts) >= 2:
                    ticker = parts[1].upper()
                    norm_name = normalize_company_name(name)
                    
                    if ticker not in seen_symbols and norm_name not in seen_normalized_names:
                        seen_symbols.add(ticker)
                        seen_normalized_names.add(norm_name)
                        display_str = f"{name} ({ticker}) [Screener/IN]"
                        combined_choices[display_str] = ticker
    except Exception:
        pass

    # 2. Query Yahoo Finance Search API for unique Indian market matches
    yf_search_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={requests.utils.quote(query)}"
    try:
        time.sleep(0.3)
        res = requests.get(yf_search_url, headers=HEADERS, timeout=5)
        if res.status_code == 200:
            data = res.json()
            for quote in data.get("quotes", []):
                sym = quote.get("symbol", "").upper()
                region = quote.get("region", "").upper()
                exchange = quote.get("exchange", "").upper()
                
                is_indian_exchange = exchange in ["NSI", "BSE", "NSE", "BOM"] or sym.endswith((".NS", ".BO"))
                is_indian_region = region == "IN"
                
                if is_indian_region or is_indian_exchange:
                    ticker = sym.split(".")[0]
                    name = clean_txt(quote.get("shortName") or quote.get("longName") or ticker)
                    norm_name = normalize_company_name(name)
                    
                    if ticker in seen_symbols or norm_name in seen_normalized_names:
                        continue
                        
                    seen_symbols.add(ticker)
                    seen_normalized_names.add(norm_name)
                    display_str = f"{name} ({ticker}) [Yahoo/IN]"
                    combined_choices[display_str] = ticker
    except Exception:
        pass

    if not combined_choices:
        console.print(f"[bold red]No Indian equities found matching '{query}'. Verify the symbol or type a more specific name.[/bold red]")
        return None, None

    if screener_hit_limit:
        console.print("[dim yellow]ℹ️ Note: Screener search reached its 8-result autocomplete limit. If your specific stock is missing, try providing a more precise name or symbol.[/dim yellow]")
        console.print()

    choices = list(combined_choices.keys())

    if len(choices) == 1:
        selection = choices[0]
        console.print(f"[bold green]✔ Exact match found:[/bold green] {selection}")
    else:
        console.print(f"[bold yellow]Found {len(choices)} Indian market matches (Combined Screener & Yahoo). Select target company:[/bold yellow]")
        try:
            selection = inquirer.select(
                message="Use arrow keys to select:",
                choices=choices,
            ).execute()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[bold green]Goodbye![/bold green]")
            sys.exit(0)
            
        if not selection:
            return None, None
            
        console.print(f"[bold green]🎯 Target Locked:[/bold green] {selection}")

    clean_ticker = combined_choices[selection]
    company_name = clean_txt(selection.split('(')[0])

    return clean_ticker, company_name

# ==========================================
# MODULE 2: DEEP FINANCIAL & MARKET SHARE SCRAPING
# ==========================================

def fetch_live_price_data(clean_ticker):
    price_data = {}
    stock = None

    with console.status(f"[bold yellow]⚡ [LIVE] Fetching real-time market data & history for {clean_ticker}.NS...[/bold yellow]", spinner="dots"):
        try:
            time.sleep(0.3)
            test_stock = yf.Ticker(f"{clean_ticker}.NS")
            hist = test_stock.history(period="1y")
            if not hist.empty:
                stock = test_stock
        except Exception:
            pass
        
    if not stock:
        console.print(f"[bold yellow]ℹ️ Stock could not be found in NSE, checking BSE for {clean_ticker}...[/bold yellow]")
        with console.status(f"[bold yellow]⚡ [LIVE] Fetching real-time market data & history for {clean_ticker}.BO...[/bold yellow]", spinner="dots"):
            try:
                time.sleep(0.3)
                test_stock = yf.Ticker(f"{clean_ticker}.BO")
                hist = test_stock.history(period="1y")
                if not hist.empty:
                    stock = test_stock
            except Exception:
                pass

    if not stock:
        stock = yf.Ticker(f"{clean_ticker}.NS")

    try:
        info = stock.info
        hist_5y = stock.history(period="5y")
        hist_1mo = stock.history(period="1mo")
        
        price_5y_ago = None
        price_4y_ago = None
        price_3y_ago = None
        price_2y_ago = None
        price_1y_ago = None
        price_1mo_ago = round(hist_1mo['Close'].iloc[0], 2) if not hist_1mo.empty else None
        
        if not hist_5y.empty:
            latest_date = hist_5y.index[-1]
            earliest_date = hist_5y.index[0]
            for y_target in [5, 4, 3, 2, 1]:
                target_date = latest_date - pd.Timedelta(days=int(y_target * 365.25))
                if target_date >= earliest_date:
                    idx = (hist_5y.index - target_date).to_series().abs().argmin()
                    p_val = round(hist_5y['Close'].iloc[idx], 2)
                    if y_target == 5: price_5y_ago = p_val
                    elif y_target == 4: price_4y_ago = p_val
                    elif y_target == 3: price_3y_ago = p_val
                    elif y_target == 2: price_2y_ago = p_val
                    elif y_target == 1: price_1y_ago = p_val
        
        raw_div_yield = info.get("dividendYield", 0)
        div_yield = round(raw_div_yield * 100 if raw_div_yield <= 1 else raw_div_yield, 2) if raw_div_yield else 0.0
        
        trailing_pe = info.get("trailingPE")
        if trailing_pe is not None:
            try:
                trailing_pe = float(trailing_pe)
                if math.isinf(trailing_pe) or math.isnan(trailing_pe):
                    trailing_pe = None
            except:
                trailing_pe = None

        price_data = {
            "current_price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "pe_ratio": trailing_pe,
            "market_cap_cr": round(info.get("marketCap", 0) / 1e7, 2) if info.get("marketCap") else 0,
            "dividend_yield": div_yield,
            "volume_today": info.get("regularMarketVolume", 0),
            "volume_avg": info.get("averageVolume", 0),
            "price_5y_ago": price_5y_ago,
            "price_4y_ago": price_4y_ago,
            "price_3y_ago": price_3y_ago,
            "price_2y_ago": price_2y_ago,
            "price_1y_ago": price_1y_ago,
            "price_1mo_ago": price_1mo_ago
        }
    except Exception:
        pass
            
    return price_data

def check_sebi_surveillance_watchlist(clean_ticker):
    surveillance_status = []
    with console.status(f"[bold cyan]🛡️ [LIVE] Checking SEBI / NSE Surveillance Watchlists...[/bold cyan]", spinner="dots"):
        try:
            time.sleep(0.3)
            session = requests.Session()
            session.headers.update(HEADERS)
            session.get("https://www.nseindia.com", timeout=5)

            nse_meta_url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
            res = session.get(nse_meta_url, timeout=5)
            if res.status_code == 200:
                df_nse = pd.read_csv(io.BytesIO(res.content))
                df_nse.columns = df_nse.columns.str.strip()
                match_row = df_nse[df_nse['SYMBOL'] == clean_ticker.upper()]
                if not match_row.empty:
                    series = match_row.iloc[0].get('SERIES', 'EQ')
                    if series in ['BZ', 'BE']:
                        surveillance_status.append(f"Trade-for-Trade / Restricted Series ({series})")
        except Exception:
            pass
            
        try:
            time.sleep(0.3)
            scr_url = f"https://www.screener.in/company/{clean_ticker}/"
            r = requests.get(scr_url, headers=HEADERS, timeout=5)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, 'html.parser')
                text_content = soup.get_text().lower()
                if "surveillance" in text_content or "gsm" in text_content or "asm" in text_content:
                    surveillance_status.append("Flagged under NSE/BSE Surveillance or GSM/ASM framework.")
        except Exception:
            pass

    return surveillance_status

def scrape_screener_deep_financials(clean_ticker):
    url = f"https://www.screener.in/company/{clean_ticker}/consolidated/"
    ratios = {}
    shareholding = {}
    pnl_data = {}
    incorporation_date = "N/A"
    market_share_pct = None

    with console.status(f"[bold cyan]🔍 [LIVE] Fetching primary financials & peer market share from Screener.in...[/bold cyan]", spinner="dots"):
        for target_url in [url, f"https://www.screener.in/company/{clean_ticker}/"]:
            try:
                time.sleep(0.4)
                response = requests.get(target_url, headers=HEADERS, timeout=10)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, "html.parser")
                    
                    for elem in soup.find_all(['p', 'div', 'span']):
                        txt = clean_txt(elem.get_text())
                        if "incorporated" in txt.lower():
                            match = re.search(r'(incorporated\s+in\s+\d{4}[^.!?]*[.!?]?)', txt, re.IGNORECASE)
                            if match:
                                inc_clean = clean_txt(match.group(1))
                                incorporation_date = inc_clean[0].upper() + inc_clean[1:] if inc_clean else inc_clean
                            else:
                                incorporation_date = sanitize_scraped_description(txt)
                            break

                    top_ratios = soup.find("ul", id="top-ratios")
                    if top_ratios:
                        for li in top_ratios.find_all("li"):
                            name = clean_txt(li.find("span", class_="name").text if li.find("span", class_="name") else "")
                            value = clean_txt(li.find("span", class_="number").text if li.find("span", class_="number") else "")
                            if name and value: 
                                ratios[name.lower()] = value
                    
                    if not ratios:
                        for card in soup.find_all("div", class_="card"):
                            for li in card.find_all("li"):
                                name = clean_txt(li.find("span", class_="name").text if li.find("span", class_="name") else "")
                                value = clean_txt(li.find("span", class_="number").text if li.find("span", class_="number") else "")
                                if name and value:
                                    ratios[name.lower()] = value

                    peer_table = None
                    for tbl in soup.find_all("table"):
                        t_txt = tbl.get_text().lower()
                        if "mar cap" in t_txt or "market cap" in t_txt:
                            peer_table = tbl
                            break
                    
                    if peer_table:
                        total_peer_mcap = 0.0
                        company_mcap = 0.0
                        rows = peer_table.find_all("tr")
                        for row in rows[1:]:
                            cols = [clean_txt(td.text) for td in row.find_all(['td', 'th'])]
                            row_full_text = row.get_text().lower()
                            
                            mcap_val = 0.0
                            for c in cols:
                                cleaned = c.replace('₹', '').replace(',', '').strip()
                                try:
                                    val = float(cleaned)
                                    if val > 0:
                                        mcap_val = val
                                        break
                                except:
                                    pass
                            
                            if mcap_val > 0:
                                total_peer_mcap += mcap_val
                                is_target = clean_ticker.lower() in row_full_text or any(clean_ticker.lower() in a.get('href', '').lower() for a in row.find_all('a') if a.has_attr('href'))
                                if is_target:
                                    company_mcap = mcap_val
                        
                        if total_peer_mcap > 0 and company_mcap > 0:
                            market_share_pct = round((company_mcap / total_peer_mcap) * 100, 2)

                    sh_section = soup.find("section", id="shareholding")
                    if sh_section:
                        table = sh_section.find("table")
                        if table:
                            for row in table.find_all("tr"):
                                cols = [clean_txt(td.text) for td in row.find_all(["td", "th"]) if clean_txt(td.text)]
                                if len(cols) >= 2:
                                    row_name = cols[0].replace("+", "").strip()
                                    shareholding[row_name] = cols[-1]

                    pnl_section = soup.find("section", id="profit-loss") or soup.find("div", id="profit-loss")
                    if not pnl_section:
                        for sec in soup.find_all(['section', 'div', 'card']):
                            h2 = sec.find(['h2', 'h3'])
                            if h2 and 'profit & loss' in h2.text.lower():
                                pnl_section = sec
                                break

                    if pnl_section:
                        table = pnl_section.find("table")
                        if table:
                            headers = [clean_txt(th.text) for th in table.find_all("th") if clean_txt(th.text)]
                            for row in table.find_all("tr"):
                                cols = [clean_txt(td.text) for td in row.find_all(["td", "th"])]
                                cols = [c for c in cols if c]
                                if cols: 
                                    row_name = cols[0].replace("+", "").strip()
                                    if row_name and len(cols) > 1:
                                        pnl_data[row_name] = dict(zip(headers, cols[1:]))

                    if ratios or pnl_data:
                        break
            except Exception:
                continue

    return {
        "top_ratios": ratios, 
        "shareholding": shareholding, 
        "pnl_table": pnl_data, 
        "incorporation_date": incorporation_date,
        "market_share_pct": market_share_pct
    }

def fetch_live_news_headlines(company_name):
    encoded_name = requests.utils.quote(company_name)
    rss_url = f"https://news.google.com/rss/search?q={encoded_name}+stock+india&hl=en-IN&gl=IN&ceid=IN:en"
    with console.status(f"[bold magenta]📰 [LIVE] Querying Google News feed & deduplicating articles...[/bold magenta]", spinner="dots"):
        try:
            time.sleep(0.3)
            response = requests.get(rss_url, headers=HEADERS, timeout=10)
            response.raise_for_status()
            root = ET.fromstring(response.content)
            
            seen_titles = set()
            unique_news = []
            for item in root.findall(".//item"):
                title_elem = item.find("title")
                date_elem = item.find("pubDate")
                if title_elem is not None:
                    title = clean_txt(title_elem.text)
                    if title not in seen_titles:
                        seen_titles.add(title)
                        pub_date = date_elem.text[:16] if date_elem is not None else "Recent"
                        unique_news.append({"title": title, "date": pub_date})
                        if len(unique_news) >= 5:
                            break
            return unique_news
        except Exception:
            return []

# ==========================================
# MODULE 3: UNRESTRICTED ALL-CAP DEEP ANALYSIS ENGINE
# ==========================================

def calculate_cagr(start_value, end_value, years):
    try:
        start = float(str(start_value).replace(',', ''))
        end = float(str(end_value).replace(',', ''))
        if start <= 0 or years <= 0: return 0.0
        return ((end / start) ** (1 / years)) - 1
    except:
        return 0.0

def find_row_flexible(pnl_dict, keywords):
    for key, values in pnl_dict.items():
        key_lower = key.lower()
        if any(kw in key_lower for kw in keywords):
            return values
    return {}

def generate_nuanced_analysis(price_data, fundamental_data, news_data, surveillance_status):
    insights = []
    red_flags = []
    macro_warnings = []
    
    top_ratios = fundamental_data.get('top_ratios', {})
    shareholding = fundamental_data.get('shareholding', {})
    pnl = fundamental_data.get('pnl_table', {})
    inc_date = fundamental_data.get('incorporation_date', 'N/A')
    mkt_share = fundamental_data.get('market_share_pct')

    for k in ['current price', 'market price', 'price']:
        if k in top_ratios:
            try:
                price_data['current_price'] = float(top_ratios[k].replace('₹', '').replace(',', '').strip())
            except:
                pass

    for k in ['market capitalization', 'market cap']:
        if k in top_ratios:
            try:
                raw_mc = top_ratios[k].replace('₹', '').replace('Cr.', '').replace(',', '').strip()
                price_data['market_cap_cr'] = float(raw_mc)
            except:
                pass

    for k in ['stock p/e', 'p/e', 'price to earning']:
        if k in top_ratios:
            try:
                val = float(top_ratios[k].replace(',', '').strip())
                if not math.isinf(val) and not math.isnan(val):
                    price_data['pe_ratio'] = val
            except:
                pass

    pe_raw = price_data.get('pe_ratio')
    pe_ratio = None
    if pe_raw is not None:
        try:
            val = float(pe_raw)
            if not math.isinf(val) and not math.isnan(val):
                pe_ratio = val
        except (ValueError, TypeError):
            pe_ratio = None

    scr_div = top_ratios.get('dividend yield')
    if scr_div:
        try:
            price_data['dividend_yield'] = float(scr_div.replace('%', '').strip())
        except:
            pass
    
    if surveillance_status:
        for status in surveillance_status:
            red_flags.append(f"Regulatory Watchlist Alert: {status}")
    
    promoter_holding = shareholding.get('Promoters', 'Not Available')
    fii_holding = shareholding.get('FIIs', shareholding.get('FII', 'Not Available'))
    dii_holding = shareholding.get('DIIs', shareholding.get('DII', 'Not Available'))
    public_holding = shareholding.get('Public', 'Not Available')
    pledged_percentage = "0%"
    
    for k, v in top_ratios.items():
        if 'pledged percentage' in k or 'pledged' in k:
            pledged_percentage = v

    macro_warnings.append(
        f"Promoters: [bold]{promoter_holding}[/bold] | Pledged Shares: [bold]{pledged_percentage}[/bold] | "
        f"FIIs: [bold]{fii_holding}[/bold] | DIIs: [bold]{dii_holding}[/bold] | Public Float: [bold]{public_holding}[/bold]"
    )

    try:
        pledged_num = float(pledged_percentage.replace('%', '').strip())
        if pledged_num > 15.0:
            red_flags.append(f"High Promoter Pledging Risk: {pledged_percentage} of promoter shares are pledged.")
    except:
        pass

    mcap = price_data.get('market_cap_cr', 0)
    if mcap > 35000:
        insights.append(f"[bold blue]Market Cap / Tier:[/bold blue] Large Cap (₹{mcap:,.0f} Cr) — Established Indian corporate monopoly with robust structural resilience.")
    elif mcap >= 15000:
        insights.append(f"[bold blue]Market Cap / Tier:[/bold blue] Mid Cap (₹{mcap:,.0f} Cr) — Strong Indian growth runway with intermediate price volatility.")
    elif mcap >= 5000:
        insights.append(f"[bold blue]Market Cap / Tier:[/bold blue] Small Cap (₹{mcap:,.0f} Cr) — High multi-bagger Indian compounding potential.")
    elif mcap > 0:
        insights.append(f"[bold blue]Market Cap / Tier:[/bold blue] Micro / Nano Cap (₹{mcap:,.0f} Cr) — High sensitivity to liquidity crunches.")
    else:
        insights.append(f"[bold blue]Market Cap / Tier:[/bold blue] Unclassified / Data Unavailable")

    if mkt_share is not None:
        insights.append(f"[bold blue]Sector Market Share:[/bold blue] ~[bold]{mkt_share}%[/bold] of total peer group valuation on Screener.")

    curr_price = price_data.get('current_price')
    price_change_pct = None
    track_record_found = False
    longest_y_span = 0

    for y_span in [5, 4, 3, 2, 1]:
        p_ago = price_data.get(f'price_{y_span}y_ago')
        if curr_price and p_ago is not None:
            total_change = ((curr_price - p_ago) / p_ago) * 100
            price_change_pct = total_change
            longest_y_span = y_span
            if y_span == 1:
                if total_change > 0:
                    insights.append(f"[bold green]1-Year Price Track Record:[/bold green] 1 yr ago: ₹{p_ago} | Today: ₹{curr_price} | Gain: [bold]+{total_change:.1f}%[/bold]")
                else:
                    insights.append(f"[bold yellow]1-Year Price Track Record:[/bold yellow] 1 yr ago: ₹{p_ago} | Today: ₹{curr_price} | Phase Change: [bold]{total_change:.1f}%[/bold]")
            else:
                annual_avg_pct = (((curr_price / p_ago) ** (1 / y_span)) - 1) * 100
                if total_change > 0:
                    insights.append(f"[bold green]{y_span}-Year Price Track Record:[/bold green] {y_span} yrs ago: ₹{p_ago} | Today: ₹{curr_price} | Gain: [bold]+{total_change:.1f}%[/bold] ([bold]+{annual_avg_pct:.1f}% p.a.[/bold])")
                else:
                    insights.append(f"[bold yellow]{y_span}-Year Price Track Record:[/bold yellow] {y_span} yrs ago: ₹{p_ago} | Today: ₹{curr_price} | Phase Change: [bold]{total_change:.1f}%[/bold]")
            track_record_found = True
            break

    # Explicit 1-year price change factor tracking if multi-year is used
    price_1y_change_pct = None
    p_1y_ago = price_data.get('price_1y_ago')
    if curr_price and p_1y_ago is not None:
        price_1y_change_pct = ((curr_price - p_1y_ago) / p_1y_ago) * 100
        if track_record_found and longest_y_span > 1:
            if price_1y_change_pct > 0:
                insights.append(f"[bold green]Last Year Price Performance:[/bold green] Up [bold]+{price_1y_change_pct:.1f}%[/bold] over the past 12 months (1 yr ago: ₹{p_1y_ago} ➔ Today: ₹{curr_price}).")
            else:
                insights.append(f"[bold yellow]Last Year Price Performance:[/bold yellow] Down [bold]{price_1y_change_pct:.1f}%[/bold] over the past 12 months (1 yr ago: ₹{p_1y_ago} ➔ Today: ₹{curr_price}).")

    if not track_record_found:
        cleaned_inc = sanitize_scraped_description(inc_date)
        details = f" | {cleaned_inc}" if cleaned_inc != 'N/A' else ""
        insights.append(f"[bold yellow]Price Track Record:[/bold yellow] Newly listed or historical price series unavailable{details}")

    sales_row = find_row_flexible(pnl, ['sales', 'revenue', 'total income', 'interest earned', 'revenue from operations'])
    cagr_sales = 0
    sales_summary_str = ""
    recent_sales_summary_str = ""
    
    if sales_row:
        valid_years = [y for y in sales_row.keys() if y.lower() not in ['ttm', 'jun 24', 'sep 24', 'dec 24']]
        valid_years = [y for y in valid_years if sales_row.get(y) and str(sales_row[y]).strip() and str(sales_row[y]).strip() != '']
        
        if len(valid_years) >= 2:
            start_year, end_year = valid_years[0], valid_years[-1]
            duration = len(valid_years) - 1
            cagr_sales = round(calculate_cagr(sales_row[start_year], sales_row[end_year], duration) * 100, 2)
            sales_summary_str = f"Revenue Progression: {start_year} ({sales_row[start_year]}) ➔ {end_year} ({sales_row[end_year]}) | Growth CAGR: [bold]{cagr_sales}% p.a.[/bold]"
            
            if len(valid_years) >= 3:
                y2_start, y2_end = valid_years[-2], valid_years[-1]
                y2_cagr = round(calculate_cagr(sales_row[y2_start], sales_row[y2_end], 1) * 100, 2)
                recent_sales_summary_str = f"Revenue Progression: {y2_start} ({sales_row[y2_start]}) ➔ {y2_end} ({sales_row[y2_end]}) | Growth CAGR: [bold]{y2_cagr}% p.a.[/bold]"
            
            if cagr_sales < 0:
                red_flags.append(f"Revenue Contraction Risk: Long-term sales declined at {cagr_sales}% CAGR.")
            elif cagr_sales < 3:
                red_flags.append(f"Sluggish Sales Growth: Long-term revenue grew at only {cagr_sales}% CAGR.")

    insights.append(f"[bold cyan]Revenue Growth Audit:[/bold cyan] {sales_summary_str if sales_summary_str else 'Revenue progression unpopulated.'}")
    if recent_sales_summary_str:
        insights.append(f"[bold cyan]Revenue Growth Audit:[/bold cyan] {recent_sales_summary_str}")

    if pe_ratio is not None:
        if pe_ratio < 25:
            pe_meaning = f"P/E is {pe_ratio:.1f} (Attractive). You pay ₹{pe_ratio:.1f} for every ₹1 of annual profit generated by the company. Reasonably valued."
        elif pe_ratio <= 65:
            pe_meaning = f"P/E is {pe_ratio:.1f} (Quality Leader Premium). You pay ₹{pe_ratio:.1f} for every ₹1 of profit. High-tier businesses naturally trade at higher multiples due to institutional trust."
        else:
            pe_meaning = f"P/E is {pe_ratio:.1f} (Aggressively Priced). You pay ₹{pe_ratio:.1f} for every ₹1 of profit, leaving zero margin of error for earnings misses."
        insights.append(f"[bold cyan]Simple P/E Ratio Breakdown:[/bold cyan] {pe_meaning}")

    curr_price = price_data.get('current_price')
    price_1mo = price_data.get('price_1mo_ago')
    if curr_price and price_1mo:
        mo_change = ((curr_price - price_1mo) / price_1mo) * 100
        trend = "UP" if mo_change > 0 else "DOWN"
        news_summary = ""
        if news_data:
            latest_headline = news_data[0]['title']
            headline_date = news_data[0]['date']
            news_summary = f" | Catalyst ({headline_date}): \"{latest_headline}\""
        insights.append(f"[bold magenta]Short-Term Momentum:[/bold magenta] {trend} {abs(mo_change):.1f}% this month{news_summary}")

    # Verdict Engine incorporating P/E, Revenue CAGR, Surveillance, Long-term Price Change, and Specific Last-Year Price Change
    if pe_ratio is not None and sales_row:
        pc = price_change_pct if price_change_pct is not None else 0.0
        p1y = price_1y_change_pct if price_1y_change_pct is not None else (pc if longest_y_span == 1 else 0.0)

        if surveillance_status:
            verdict = "Verdict: Avoid (Regulatory Surveillance Watchlist)\nStock is under SEBI/NSE surveillance measures."
        elif pe_ratio < 30 and cagr_sales > 10 and p1y > 0 and pc > 0:
            verdict = "Verdict: Strong Buy\nSolid compounding revenue, positive 1-year price momentum, and reasonable valuation."
        elif pe_ratio < 30 and cagr_sales > 10 and p1y < -15:
            verdict = "Verdict: Value Accumulation Opportunity\nStrong underlying revenue growth and attractive valuation, though tempered by a 1-year price correction offering an entry window."
        elif pe_ratio >= 30 and pe_ratio <= 70 and cagr_sales >= 3 and p1y >= 0:
            verdict = "Verdict: Good Long-Term Hold / Accumulate on Dips\nFundamentally sound company with positive 1-year price trajectory and institutional backing."
        elif pe_ratio >= 30 and pe_ratio <= 70 and cagr_sales >= 3 and p1y < -15:
            verdict = "Verdict: Hold / Consolidation Phase\nFundamentally sound core business undergoing a short-term 1-year price correction; patience recommended."
        elif pe_ratio > 70 and cagr_sales > 10:
            verdict = "Verdict: Wait for a Correction\nFantastic enterprise, but current valuation and past outperformance bake in heavy future optimism."
        elif cagr_sales < 3 or p1y < -50:
            verdict = "Verdict: Mature / Distressed Asset\nSlow fundamental growth or steep 1-year wealth destruction observed."
        else:
            verdict = "Verdict: Hold / Neutral\nStable baseline performance matching industry expectations."
    else:
        missing_items = []
        if pe_ratio is None:
            missing_items.append("P/E ratio")
        if not sales_row:
            missing_items.append("revenue / P&L data")
        
        missing_str = " and ".join(missing_items) if missing_items else "core fundamental metrics"
        verdict = f"Verdict: Could not get the {missing_str} missing. What to expect next depends totally on how live prices are moving. Based on that, the verdict is Neutral."

    return insights, red_flags, macro_warnings, verdict

# ==========================================
# MODULE 4: CLI DASHBOARD RENDERER
# ==========================================

def print_dashboard(company_name, price_data, insights, red_flags, macro_warnings, verdict):
    console.clear()
    console.print()
    
    console.print(f"[bold bright_white]AUDIT REPORT: {company_name.upper()}[/bold bright_white]")
    console.print(f"[dim]Created by SecurityBong A.K.A Rahul[/dim]")
    console.print("-" * 65)
    console.print()
    
    table = Table(box=box.ROUNDED, header_style="bold magenta", expand=True, show_edge=True)
    table.add_column("Current Price", justify="center", style="green bold")
    table.add_column("P/E Ratio", justify="center", style="cyan bold")
    table.add_column("Market Cap", justify="center", style="yellow bold")
    table.add_column("Dividend Yield", justify="center", style="magenta bold")
    
    pe_val = price_data.get('pe_ratio')
    try:
        pe_val = float(pe_val) if pe_val is not None else None
        if pe_val is not None and (math.isinf(pe_val) or math.isnan(pe_val)):
            pe_val = None
    except (ValueError, TypeError):
        pe_val = None
        
    pe_str = f"{pe_val:.2f}" if isinstance(pe_val, (int, float)) else 'N/A'
    
    table.add_row(
        f"₹ {price_data.get('current_price', 'N/A')}",
        pe_str,
        f"₹ {price_data.get('market_cap_cr', 'N/A')} Cr",
        f"{price_data.get('dividend_yield', 0.0)} %"
    )
    console.print(table)
    console.print()
    
    console.print("[bold cyan]🔍 Detailed Context & Historical Growth[/bold cyan]")
    for insight in insights:
        console.print(f"  • {insight}\n")
            
    console.print("[bold magenta]🏛️ Governance & Shareholding Architecture[/bold magenta]")
    for warning in macro_warnings:
        console.print(f"  • {warning}\n")

    if red_flags:
        console.print("[bold red]🚨 Critical Risk & Warning Flags[/bold red]")
        for flag in red_flags:
            console.print(f"  [red]✖ {flag}[/red]\n")
    else:
        console.print("[bold green]✅ Health Check: Zero critical structural red flags or surveillance watchlists detected.[/bold green]")
        console.print()

    console.print("[bold yellow]🎯 Investment Verdict[/bold yellow]")
    console.print(f"[bold white]{verdict}[/bold white]")
    console.print()
    console.print("-" * 65)
    console.print("[dim]Created by SecurityBong A.K.A Rahul • For educational and analytical use only • Do not use for financial advice.[/dim]\n")

# ==========================================
# MAIN EXECUTION LOOP
# ==========================================

if __name__ == "__main__":
    try:
        while True:
            res = search_and_select_stock()
            if not res or not res[0]:
                try:
                    retry = console.input("[bold cyan]Search again? (y/n): [/bold cyan]")
                except (KeyboardInterrupt, EOFError):
                    console.print("\n[bold green]Goodbye![/bold green]")
                    break
                if retry.lower() != 'y': break
                continue
                
            clean_ticker, company_name = res
            console.print()
            price_data = fetch_live_price_data(clean_ticker)
            surveillance_status = check_sebi_surveillance_watchlist(clean_ticker)
            fundamental_data = scrape_screener_deep_financials(clean_ticker)
            news_data = fetch_live_news_headlines(company_name)
            
            insights, red_flags, macro_warnings, verdict = generate_nuanced_analysis(
                price_data, fundamental_data, news_data, surveillance_status
            )
            
            print_dashboard(company_name, price_data, insights, red_flags, macro_warnings, verdict)
            
            try:
                retry = console.input("[bold cyan]Would you like to analyze another stock? (y/n): [/bold cyan]")
            except (KeyboardInterrupt, EOFError):
                console.print("\n[bold green]Goodbye![/bold green]")
                break
            if retry.lower() != 'y':
                console.print("[bold green]Goodbye![/bold green]")
                break
            console.print("\n" + "="*50)
    except KeyboardInterrupt:
        console.print("\n[bold green]Goodbye![/bold green]")
        sys.exit(0)