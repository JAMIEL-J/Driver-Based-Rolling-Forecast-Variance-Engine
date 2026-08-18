"""Inspect what ir.hubspot.com actually returns."""
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

url = "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2022-results"
r = requests.get(url, headers=HEADERS, timeout=60)
print("status:", r.status_code, "len:", len(r.text))
print("final url:", r.url)
print("--- first 1500 chars ---")
print(r.text[:1500])
print("--- contains 'customers'?", "customers" in r.text.lower())
print("--- contains 'Total revenue'?", "Total revenue" in r.text)