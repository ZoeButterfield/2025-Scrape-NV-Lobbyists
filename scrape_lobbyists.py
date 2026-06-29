from selenium import webdriver #selenium automates web browser actions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd #pandas handles tabular data
import re #regular expressions (to find the phone numbers in the data)
import time #used for delays to ensure the page is fully loaded when scraping data
from bs4 import BeautifulSoup #parses and extracts data from the HTML
from tqdm import tqdm #progress bar for funsies

# Setup Chrome to run in headless mode with no UI, disabling sandboxing and shared memory
chrome_options = Options()
chrome_options.add_argument("--headless")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")

#launches the Chrome driver set up with options defined in prior block
service = Service()
driver = webdriver.Chrome(service=service, options=chrome_options)

# Open our page - PLEASE NOTE THAT THIS URL MUST BE CHANGED TO MATCH THE CURRENT LEGISLATIVE SESSION
url = 'https://www.leg.state.nv.us/Lobbyist/Report/LobbyistAndClients/83rd2025'
driver.get(url)

# Wait up to 30s for full data grid to actually load, returning an error if it fails to do so
try:
    WebDriverWait(driver, 30).until(
        EC.presence_of_element_located((By.CLASS_NAME, "e-gridcontent"))
    )
except:
    print("⚠️ Timeout waiting for grid table to load.")
    driver.quit()
    exit()

# Scroll to dropdown selection at bottom of page using JavaScript, waiting to ensure it actually renders
dropdown_element = driver.find_element(By.CLASS_NAME, "e-pagerdropdown")
driver.execute_script("arguments[0].scrollIntoView(true);", dropdown_element)
time.sleep(1)

# Click dropdown and select "all" so all lobbyists are shown in the table
dropdown_element.click()
time.sleep(1)

options_list = driver.find_elements(By.CLASS_NAME, "e-dropdownbase")[0].find_elements(By.TAG_NAME, "li")
for option in options_list: #fun little loop to ensure it finds the all option
    if option.text.strip().lower() == 'all':
        option.click()
        break

# Wait for[ever] all lobbyists to load, waiting until more than 100 rows have loaded and then an extra 2 seconds to be super sure
WebDriverWait(driver, 30).until(
    lambda driver: len(driver.find_element(By.CLASS_NAME, "e-gridcontent").find_element(By.TAG_NAME, "tbody").find_elements(By.TAG_NAME, "tr")) > 100
)
time.sleep(2)

# Scrapes table, finding the body of the grid (tbody) and grabbing all row elements (tr)
table_body = driver.find_element(By.CLASS_NAME, "e-gridcontent").find_element(By.TAG_NAME, "tbody")
rows = table_body.find_elements(By.TAG_NAME, "tr")

lobbyists_data = [] #initializes list to store parsed lobbyist data

#loops through rows, tracking with progress bar and skipping any rows with fewer than 4 columns
for row in tqdm(rows, desc="Scraping lobbyists"):
    cols = row.find_elements(By.TAG_NAME, "td")
    if len(cols) < 4:
        continue

    try:
        full_block = cols[1].text.strip()   # text details of lobbyists
        clients_html = cols[3].get_attribute('innerHTML')  # Get full HTML to see the clients, bc they contain nested tags like <b>
    except:
        continue

    # client parsing identifying names as bolded and removing addresses which are regular text
    soup = BeautifulSoup(clients_html, 'html.parser')
    bolded_clients = [b_tag.get_text(strip=True) for b_tag in soup.find_all('b')]
    clients = ', '.join(bolded_clients)  # Comma-separated list

    # Parse Name, Phone, Email, & Status - assuming first line to be lobbyist's name
    name = ''
    email = ''
    phone = ''
    status = ''

    lines = full_block.split('\n')

    if lines:
        name = lines[0].strip()

    for line in lines[1:]:
        line = line.strip()
        if line.lower().startswith('status:'):
            status = line.split('Status:')[1].strip()
        elif line.lower().startswith('contact:'):
            email = line.split('Contact:')[1].strip()
        elif re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', line): #ONLY checks for US phone number patterns using regex
            phone = line.strip()

    lobbyists_data.append({
        'Name': name,
        'Phone': phone,
        'Email': email,
        'Clients': clients,
        'Status': status
    })

# End the Selenium session
driver.quit()

# Save the data to a readable table
df = pd.DataFrame(lobbyists_data)
df.to_excel('nevada_lobbyists_final.xlsx', index=False)

#Be sure to double-check that the number of lobbyists scraped matches the total number on NELIS
print(f"✅ Successfully scraped and saved {len(lobbyists_data)} lobbyists to 'nevada_lobbyists_final.xlsx'")
