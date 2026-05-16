##  Project Overview

**Currency Converter Pro** is a professional, feature-rich currency exchange application that provides real-time conversion rates for 160+ world currencies. Built with Python and Tkinter, it offers both **GUI** and **CLI** versions with comprehensive features including conversion history, favorites management, interactive charts, and data export capabilities.

###  Purpose
- Convert currencies instantly using live exchange rates
- Track conversion history for financial analysis
- Manage favorite currencies for quick access
- Visualize rate trends with interactive charts
- Export data for record-keeping and reporting

---

##  Features

### Core Features
| Feature | Description |
|---------|-------------|
| **Real-Time Conversion** | Live rates from ExchangeRate API |
| **160+ Currencies** | All major world currencies supported |
| **Multi-Currency Preview** | View 12 currencies at once |
| **Instant Swap** | Swap base/target currencies with one click |
| **Inverse Rates** | Show both direct and inverse exchange rates |

###  Advanced Features
| Feature | Description |
|---------|-------------|
| **Smart Caching** | 1-hour cache to reduce API calls |
| **Offline Mode** | Uses cached rates when offline |
| **Auto-Refresh** | Rates update every 60 seconds |
| **Error Handling** | Graceful fallback to secondary API |
| **Dual API Support** | Primary + Fallback API for reliability |

###  Data Management
| Feature | Description |
|---------|-------------|
| **Conversion History** | Stores last 100 conversions |
| **Export Options** | CSV and JSON export formats |
| **Favorites List** | Save frequently used currencies |
| **Clear History** | One-click history deletion |

###  Visualization
| Feature | Description |
|---------|-------------|
| **Sparkline Charts** | 24-hour rate trends |
| **Bar Charts** | Cross-rate comparisons |
| **Live Rates Table** | Sortable, searchable rates |



### Step 2: Install Dependencies
```bash
# For GUI Version
pip install -r requirements.txt

# Or manually:
pip install requests matplotlib pillow
```

### Step 3: Run the Application
```bash
# GUI Version (Recommended)
python currency_converter.py


### Sample API Response
```json
{
  "base": "USD",
  "date": "2024-01-15",
  "rates": {
    "PKR": 278.50,
    "INR": 83.20,
    "EUR": 0.92,
    "GBP": 0.79
  }


##  Technology Stack

| Component | Technology |
|-----------|------------|
| **Language** | Python 3.8+ |
| **GUI Framework** | Tkinter / ttk |
| **API Communication** | urllib / requests |
| **Data Storage** | JSON / CSV |
| **Threading** | Python threading module |



##  Configuration

### Cache Duration


### Auto-Refresh Interval


### History Limit

##  Troubleshooting

| Issue | Solution |
|-------|----------|
| **"No module named 'requests'"** | Run `pip install requests` |
| **API connection failed** | Check internet, then refresh rates |
| **Blank GUI on startup** | Wait 3-5 seconds for initial fetch |
| **History not saving** | Check `currency_data` folder permissions |
| **Wrong exchange rates** | Click "Refresh Rates" button |

---

## 📈 Performance

| Metric | Value |
|--------|-------|
| **Startup Time** | 2-3 seconds |
| **Conversion Speed** | < 100ms |
| **API Call Frequency** | 1 call/minute (auto-refresh) |
| **Memory Usage** | ~50MB |
| **Cache Size** | ~50KB |

---

##  Error Handling

The application handles:
- ✅ Network failures (uses cached rates)
- ✅ Invalid currency codes
- ✅ API timeout (5-second fallback)
- ✅ Empty user inputs
- ✅ Negative amounts
- ✅ File write permissions



##  Final Note

**Currency Converter Pro** demonstrates professional software development practices including API integration, GUI design, data persistence, error handling, and comprehensive documentation. It's ready for portfolio, job applications, or real-world use.


**Made with  using Python**




## API Used
ExchangeRate-API (free tier) + Frankfurter fallback

