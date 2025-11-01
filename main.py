import time
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
import json
from datetime import datetime
import re

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import IntPrompt, Prompt


class FinanceType(Enum):
    CURRENCY = "currency"
    STOCK_INDEX = "stock_index"
    CRYPTO = "crypto"


@dataclass
class FinanceData:
    type: FinanceType
    query: str
    current_value: Optional[str] = None
    change: Optional[str] = None
    percentage_change: Optional[str] = None
    timestamp: Optional[str] = None
    additional_info: Dict[str, Any] = None
    amount: Optional[float] = None  # Tambahan untuk jumlah yang dikonversi
    from_currency: Optional[str] = None
    to_currency: Optional[str] = None


class FinanceScraper:
    def __init__(self, headless: bool = False):
        self.console = Console()
        self.setup_logging()
        self.driver = None
        self.headless = headless
        self.setup_driver()
        
    def setup_logging(self):
        """Setup advanced logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('finance_scraper.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def setup_driver(self):
        """Setup Chrome driver dengan stealth options yang lebih advanced"""
        try:
            options = Options()
            
            if self.headless:
                options.add_argument("--headless=new")
            
            # REMOVE automation indicators
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
            options.add_experimental_option('useAutomationExtension', False)
            
            # REALISTIC user profile settings
            options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            options.add_argument("--disable-web-security")
            options.add_argument("--allow-running-insecure-content")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            
            # WINDOW SETTINGS - make it look real
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--start-maximized")
            
            self.driver = webdriver.Chrome(options=options)
            
            # REMOVE Selenium indicators
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                "userAgent": 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            })
            
            # Remove automation flags
            self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': '''
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
                    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                '''
            })
            
            self.logger.info("Stealth Chrome driver initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize driver: {e}")
            raise
    
    def display_welcome(self):
        """Display beautiful welcome message"""
        welcome_text = """
╔══════════════════════════════════════════════════════════════╗
║                    💰 FINANCE INFO ASSISTANT 💰             ║
║                           CLI  Edition                       ║
╚══════════════════════════════════════════════════════════════╝
        """
        self.console.print(Panel(welcome_text, style="bold cyan"))
    
    def get_user_input(self) -> Optional[FinanceData]:
        """Get user input with rich interface"""
        self.console.print("\n[bold yellow]📊 Pilih jenis data finansial:[/bold yellow]")
        
        choices = {
            "1": ("Kurs Mata Uang", FinanceType.CURRENCY),
            "2": ("Indeks Saham", FinanceType.STOCK_INDEX),
            "3": ("Cryptocurrency", FinanceType.CRYPTO)
        }
        
        for key, (description, _) in choices.items():
            self.console.print(f"   [green]{key}.[/green] {description}")
        
        try:
            choice = IntPrompt.ask(
                "\n[bold]Pilih opsi[/bold]",
                choices=["1", "2", "3"],
                default="1"
            )
            
            finance_type = choices[str(choice)][1]
            
            if finance_type == FinanceType.CURRENCY:
                from_curr = Prompt.ask("💰 [bold]Dari mata uang[/bold]", default="USD").upper()
                to_curr = Prompt.ask("💵 [bold]Ke mata uang[/bold]", default="IDR").upper()
                
                # Tanya jumlah yang ingin dikonversi
                amount_input = Prompt.ask(
                    f"💎 [bold]Jumlah {from_curr} yang ingin dikonversi[/bold]",
                    default="1"
                )
                
                # Parse amount, handle koma sebagai decimal separator
                try:
                    amount = float(amount_input.replace(',', '.'))
                except ValueError:
                    self.console.print("[red]❌ Jumlah tidak valid, menggunakan default 1[/red]")
                    amount = 1.0
                
                # Buat query berdasarkan jumlah
                if amount == 1:
                    query = f"{from_curr} to {to_curr} exchange rate"
                else:
                    query = f"{amount} {from_curr} to {to_curr}"
                
                finance_data = FinanceData(
                    type=finance_type, 
                    query=query,
                    amount=amount,
                    from_currency=from_curr,
                    to_currency=to_curr
                )
                return finance_data
                
            elif finance_type == FinanceType.STOCK_INDEX:
                index_name = Prompt.ask(
                    "📈 [bold]Indeks saham[/bold]",
                    default="IHSG"
                )
                query = f"{index_name} stock index today"
                
            else:  # CRYPTO
                crypto_name = Prompt.ask(
                    "₿ [bold]Cryptocurrency[/bold]",
                    default="Bitcoin"
                )
                query = f"{crypto_name} price USD"
            
            return FinanceData(type=finance_type, query=query)
            
        except KeyboardInterrupt:
            self.console.print("\n[red]❌ Operasi dibatalkan oleh pengguna[/red]")
            return None
        except Exception as e:
            self.logger.error(f"Error in user input: {e}")
            return None
    
    def scrape_finance_data(self, finance_data: FinanceData) -> Optional[FinanceData]:
        """Scrape financial data dengan human-like behavior"""
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                transient=True,
            ) as progress:
                task = progress.add_task("🔍 Mencari data finansial...", total=None)
                
                self.console.print("[yellow]🛡️ Menggunakan stealth mode...[/yellow]")
                time.sleep(1)
                
                # Gunakan approach yang lebih natural
                self.driver.get("https://www.google.com")
                time.sleep(2)  # Tunggu homepage load
                
                # Cari via search box (lebih natural daripada direct URL)
                search_box = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.NAME, "q"))
                )
                
                # Type seperti manusia (perlahan)
                search_box.clear()
                for char in finance_data.query:
                    search_box.send_keys(char)
                    time.sleep(0.05)  # Delay typing seperti manusia
                
                search_box.send_keys(Keys.RETURN)
                
                # FIX: Gunakan condition yang sederhana
                WebDriverWait(self.driver, 20).until(
                    EC.presence_of_element_located((By.ID, "search"))
                )
                
                # Scroll sedikit seperti manusia
                self.driver.execute_script("window.scrollTo(0, 200);")
                time.sleep(2)
                
                # Get page source and parse
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                
                # Extract data
                if finance_data.type == FinanceType.CURRENCY:
                    return self._extract_currency_data(soup, finance_data)
                elif finance_data.type == FinanceType.STOCK_INDEX:
                    return self._extract_stock_data(soup, finance_data)
                else:
                    return self._extract_crypto_data(soup, finance_data)
                    
        except TimeoutException:
            self.console.print("[red]❌ Timeout: Google membutuhkan verifikasi CAPTCHA[/red]")
            self.console.print("[yellow]💡 Tips: Coba jalankan lagi dalam beberapa menit[/yellow]")
            return None
        except Exception as e:
            self.logger.error(f"Scraping error: {e}")
            self.console.print(f"[red]❌ Error: {e}[/red]")
            return None
    
    def _extract_currency_data(self, soup: BeautifulSoup, finance_data: FinanceData) -> FinanceData:
        """Extract currency exchange data dengan selector yang diperbaiki"""
        try:
            # Selector yang lebih komprehensif untuk Google Currency Converter
            selectors = [
                'span[class*="DFlfde"]',  # Main currency value
                'span[class*="SwHCTb"]',  # Alternative class
                '.lWzCpb',               # New Google finance class
                '.a61j6',                # Another possible class
                '.zzDege',               # Yet another class
                '[data-value]',          # Data attribute
                '.b1hJbf',              # Sometimes this class
                '.iBp4i',               # Additional class
                '.rynFsc',              # New class
                '.ygMRqf',              # Another new class
                '.pclqee',              # Crypto/stock class that might work
                '.YMlKec',              # Common finance class
            ]
            
            # Coba semua selector
            for selector in selectors:
                elements = soup.select(selector)
                for element in elements:
                    text = element.text.strip()
                    # Filter yang kemungkinan nilai currency (mengandung angka dan titik/koma)
                    if (any(char.isdigit() for char in text) and 
                        ('.' in text or ',' in text) and 
                        len(text) < 20):  # Tidak terlalu panjang
                        
                        # Skip jika mengandung teks seperti "currency" atau nama mata uang
                        if not any(word in text.lower() for word in ['currency', 'dollar', 'rupiah', 'yen', 'euro', 'pound']):
                            finance_data.current_value = text
                            self.logger.info(f"Found currency value: {text} with selector: {selector}")
                            break
                if finance_data.current_value:
                    break
            
            # Jika belum ketemu, cari dengan pattern matching
            if not finance_data.current_value:
                # Cari elemen yang mengandung data-value attribute
                value_elements = soup.find_all(attrs={"data-value": True})
                for element in value_elements:
                    data_value = element.get('data-value', '')
                    if data_value and any(char.isdigit() for char in data_value):
                        # Validasi bahwa ini kemungkinan nilai currency
                        try:
                            float(data_value.replace(',', ''))
                            finance_data.current_value = data_value
                            self.logger.info(f"Found currency value from data-value: {data_value}")
                            break
                        except ValueError:
                            continue
            
            # Cari perubahan harga
            change_selectors = [
                'span[class*="vLqKYe"]',
                '.WNxHNe',
                '.zym1ie',
                '[data-change]',
                '.JwB6zf',
                '.BAHZnc',
                '.ayqGOc',
                '.qeYvJb'
            ]
            
            for selector in change_selectors:
                change_element = soup.select_one(selector)
                if change_element and change_element.text.strip():
                    change_text = change_element.text.strip()
                    # Pastikan ini adalah perubahan angka, bukan teks deskriptif
                    if any(char in change_text for char in ['+', '-', '−', '%']):
                        finance_data.change = change_text
                        break
            
            # Jika masih tidak ada perubahan, cari dengan regex pattern
            if not finance_data.change:
                change_patterns = soup.find_all(text=re.compile(r'[+-−]\d+\.?\d*%?'))
                for pattern in change_patterns:
                    if pattern.strip() and len(pattern.strip()) < 20:
                        finance_data.change = pattern.strip()
                        break
                    
            finance_data.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
        except Exception as e:
            self.logger.warning(f"Could not extract currency data: {e}")
        
        return finance_data
    
    def _extract_stock_data(self, soup: BeautifulSoup, finance_data: FinanceData) -> FinanceData:
        """Extract stock index data dengan selector yang lebih spesifik"""
        try:
            # Selector yang lebih spesifik untuk harga saham
            selectors = [
                'span[class*="IsqQVc"]',
                '.YMlKec',
                '.P2Luy',
                '.wx62f',
                '.DnJfK',
                '.pclqee',
                '.lWzCpb',
                '.b1hJbf'
            ]
            
            for selector in selectors:
                price_element = soup.select_one(selector)
                if price_element and price_element.text.strip():
                    text = price_element.text.strip()
                    # Validasi bahwa ini angka dan tidak terlalu panjang
                    if (any(char.isdigit() for char in text) and 
                        len(text) < 50 and  # Batasi panjang maksimal
                        not any(time_period in text.lower() for time_period in 
                            ['hari', 'bulan', 'tahun', 'today', 'week', 'month', 'year'])):  # Exclude time periods
                        
                        finance_data.current_value = text
                        self.logger.info(f"Found stock price with selector: {selector} - Value: {text}")
                        break
            
            # Jika masih terlalu panjang, coba bersihkan teks
            if finance_data.current_value and len(finance_data.current_value) > 20:
                # Coba ekstrak hanya angka dan persentase
                import re
                clean_value = re.search(r'[−\-+]?\d+[,.]?\d*\s*\(?\d*[,.]?\d*%?\)?', finance_data.current_value)
                if clean_value:
                    finance_data.current_value = clean_value.group().strip()
            
            # Cari perubahan dengan selector yang lebih spesifik
            change_selectors = [
                'span[class*="WlRRw"]',
                '.JwB6zf',
                '.BAHZnc',
                '[data-change]',
                '.AYBNlb',
                '.zWwE1e',
                'span[class*="JwB6zf"]'
            ]
            
            for selector in change_selectors:
                change_element = soup.select_one(selector)
                if change_element and change_element.text.strip():
                    change_text = change_element.text.strip()
                    # Filter hanya yang mengandung pattern perubahan (angka dengan +,-,%)
                    if (any(char in change_text for char in ['+', '-', '−', '%']) and
                        len(change_text) < 30 and  # Batasi panjang
                        not any(time_period in change_text.lower() for time_period in 
                            ['hari', 'bulan', 'tahun', 'today', 'week', 'month', 'year'])):
                        
                        finance_data.change = change_text
                        self.logger.info(f"Found stock change with selector: {selector} - Value: {change_text}")
                        break
            
            # Jika perubahan masih terlalu panjang, bersihkan
            if finance_data.change and len(finance_data.change) > 20:
                clean_change = re.search(r'[−\-+]?\d+[,.]?\d*\s*\(?\d*[,.]?\d*%?\)?', finance_data.change)
                if clean_change:
                    finance_data.change = clean_change.group().strip()
                        
            finance_data.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
        except Exception as e:
            self.logger.warning(f"Could not extract stock data: {e}")
        
        return finance_data
    
    def _extract_crypto_data(self, soup: BeautifulSoup, finance_data: FinanceData) -> FinanceData:
        """Extract cryptocurrency data dengan multiple selectors"""
        try:
            # Multiple selectors untuk crypto
            selectors = [
                'span[class*="pclqee"]',
                '.YMlKec',
                '.P2Luy',
                '.wx62f',
                '.DnJfK',
                '.lWzCpb',
                '.b1hJbf'
            ]
            
            for selector in selectors:
                price_element = soup.select_one(selector)
                if price_element and price_element.text.strip():
                    text = price_element.text.strip()
                    # Validasi bahwa ini angka (harga crypto)
                    if any(char.isdigit() for char in text):
                        finance_data.current_value = price_element.text.strip()
                        self.logger.info(f"Found crypto price with selector: {selector}")
                        break
                    
            finance_data.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
        except Exception as e:
            self.logger.warning(f"Could not extract crypto data: {e}")
        
        return finance_data
    
    def display_results(self, finance_data: FinanceData):
        """Display results in a beautiful table"""
        if not finance_data.current_value:
            self.console.print("[red]❌ Tidak dapat menemukan data yang diminta[/red]")
            self.console.print("[yellow]💡 Coba gunakan kata kunci yang berbeda[/yellow]")
            return
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Metric", style="dim", width=20)
        table.add_column("Value", style="bold green")
        
        table.add_row("Jenis", finance_data.type.value.title())
        table.add_row("Query", finance_data.query)
        
        # Tampilkan hasil konversi khusus untuk currency dengan amount
        if finance_data.type == FinanceType.CURRENCY and finance_data.amount and finance_data.amount != 1:
            table.add_row("Jumlah", f"{finance_data.amount} {finance_data.from_currency}")
            table.add_row("Hasil Konversi", f"{finance_data.current_value} {finance_data.to_currency}")
        else:
            table.add_row("Nilai Saat Ini", finance_data.current_value or "N/A")
        
        if finance_data.change:
            change_style = "red" if "−" in finance_data.change or "-" in finance_data.change else "green"
            table.add_row("Perubahan", f"[{change_style}]{finance_data.change}[/{change_style}]")
        
        if finance_data.timestamp:
            table.add_row("Waktu", finance_data.timestamp)
        
        self.console.print(Panel(table, title="📊 Hasil Data Finansial", style="cyan"))
        
        # Additional info panel
        info_panel = Panel(
            "💡 [yellow]Tips:[/yellow] Data diambil dari Google Search secara real-time\n"
            "⏰ Data diperbarui setiap kali melakukan pencarian\n"
            "🛡️ Menggunakan stealth mode untuk menghindari deteksi",
            style="blue"
        )
        self.console.print(info_panel)
    
    def save_to_file(self, finance_data: FinanceData, filename: str = None):
        """Save results to file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"finance_data_{timestamp}.json"
        
        try:
            data_dict = {
                'type': finance_data.type.value,
                'query': finance_data.query,
                'current_value': finance_data.current_value,
                'change': finance_data.change,
                'timestamp': finance_data.timestamp,
                'retrieved_at': datetime.now().isoformat()
            }
            
            # Tambahkan info tambahan untuk currency conversion
            if finance_data.type == FinanceType.CURRENCY:
                data_dict.update({
                    'amount': finance_data.amount,
                    'from_currency': finance_data.from_currency,
                    'to_currency': finance_data.to_currency
                })
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data_dict, f, indent=2, ensure_ascii=False)
            
            self.console.print(f"[green]✅ Data disimpan ke: {filename}[/green]")
            
        except Exception as e:
            self.logger.error(f"Failed to save file: {e}")
            self.console.print("[red]❌ Gagal menyimpan data[/red]")
    
    def run(self):
        """Main execution method"""
        try:
            self.display_welcome()
            
            while True:
                finance_data = self.get_user_input()
                
                if not finance_data:
                    break
                
                result = self.scrape_finance_data(finance_data)
                
                if result:
                    self.display_results(result)
                    
                    # Ask to save
                    save_choice = Prompt.ask(
                        "💾 Simpan hasil ke file?",
                        choices=["y", "n"],
                        default="y"
                    )
                    
                    if save_choice.lower() == 'y':
                        self.save_to_file(result)
                
                # Ask to continue
                continue_choice = Prompt.ask(
                    "\n🔄 Lanjutkan pencarian lain?",
                    choices=["y", "n"],
                    default="y"
                )
                
                if continue_choice.lower() != 'y':
                    self.console.print("[green]👋 Terima kasih telah menggunakan Finance Info Assistant![/green]")
                    break
                
                self.console.print("[yellow]⏳ Menunggu 3 detik sebelum pencarian berikutnya...[/yellow]")
                time.sleep(3)  # Jeda antar request
                print()
                
        except KeyboardInterrupt:
            self.console.print("\n[red]❌ Program dihentikan oleh pengguna[/red]")
        except Exception as e:
            self.logger.error(f"Unexpected error: {e}")
            self.console.print(f"[red]❌ Error tak terduga: {e}[/red]")
        finally:
            if self.driver:
                self.driver.quit()
                self.logger.info("Browser closed")


def main():
    """Main function"""
    try:
        # You can set headless=True for production use
        scraper = FinanceScraper(headless=False)
        scraper.run()
    except Exception as e:
        console = Console()
        console.print(f"[red]❌ Failed to start application: {e}[/red]")


if __name__ == "__main__":
    main()