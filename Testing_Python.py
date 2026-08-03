import requests
import json

# =====================================================================
# 1. CLINICAL RULE ENGINE & REFERENCE DATABASE (Pharmacy Module)
# =====================================================================
# Hardcoded reference list of common household chemical triggers
DEFAULT_KNOWN_TRIGGERS = [
    "fragrance", "parfum", "perfume", "bleach", "sodium hypochlorite",
    "ammonia", "formaldehyde", "phthalates", "quaternary ammonium",
    "benzalkonium chloride", "limonene", "linalool", "sulfites"
]

def analyze_ingredients_locally(ingredient_text: str, custom_user_triggers: list = None) -> dict:
    """
    Cross-references ingredient text against both the standard reference list
    and any personalized triggers set in the patient's profile.
    """
    if not ingredient_text:
        return {
            "hazard_level": "UNKNOWN",
            "detected_triggers": [],
            "message": "No ingredient information provided."
        }
    
    text_lower = ingredient_text.lower()
    found_triggers = []
    
    # Combine baseline database with personalized patient triggers
    active_watch_list = set(DEFAULT_KNOWN_TRIGGERS)
    if custom_user_triggers:
        active_watch_list.update([t.lower() for t in custom_user_triggers])

    for trigger in active_watch_list:
        if trigger in text_lower:
            found_triggers.append(trigger.capitalize())

    # Determine risk level based on trigger counts
    if len(found_triggers) == 0:
        hazard_level = "LOW"
        message = "No major irritants or personal triggers detected."
    elif len(found_triggers) <= 2:
        hazard_level = "MEDIUM"
        message = f"Contains {len(found_triggers)} potential respiratory irritant(s)."
    else:
        hazard_level = "HIGH"
        message = f"Caution: Contains {len(found_triggers)} asthma triggers matched to patient profile."

    return {
        "hazard_level": hazard_level,
        "detected_triggers": found_triggers,
        "message": message
    }


# =====================================================================
# 2. NIH PUBCHEM API (Dynamic Online Chemical Reference)
# =====================================================================
def check_chemical_pubchem(chemical_name: str) -> dict:
    """
    Dynamically queries NIH PubChem REST API URL for live chemical hazard verification.
    """
    clean_name = chemical_name.strip().lower()
    api_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{clean_name}/property/Title,IUPACName,MolecularWeight/JSON"
    headers = {"User-Agent": "AeroShieldApp/1.0 (Student Academic Project)"}
    
    try:
        response = requests.get(api_url, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            compound_info = data['PropertyTable']['Properties'][0]
            return {
                "success": True,
                "chemical": compound_info.get("Title"),
                "cid": compound_info.get("CID"),
                "source": "NIH PubChem Live Database"
            }
        else:
            return {"success": False, "error": f"Chemical '{chemical_name}' not found in PubChem."}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =====================================================================
# 3. BARCODE SCANNING MODULE (Open Food Facts API)
# =====================================================================
def scan_product_barcode(barcode: str, custom_triggers: list = None) -> dict:
    """
    Fetches product information using Open Food Facts REST API
    and runs ingredient hazard analysis against patient profile.
    """
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
    headers = {"User-Agent": "AeroShieldApp - Version 1.0"}
    
    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == 1:
                product = data.get("product", {})
                product_name = product.get("product_name", "Unknown Product")
                ingredients = product.get("ingredients_text", "")
                
                # Perform hazard analysis
                analysis = analyze_ingredients_locally(ingredients, custom_triggers)
                
                return {
                    "success": True,
                    "product_name": product_name,
                    "ingredients_raw": ingredients if ingredients else "Ingredients unavailable.",
                    "analysis": analysis
                }
            else:
                return {"success": False, "error": "Barcode not found in Open Food Facts database."}
        else:
            return {"success": False, "error": f"API HTTP Error {response.status_code}"}
            
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": f"Connection error: {str(e)}"}


# =====================================================================
# 4. ENVIRONMENTAL DATA MODULE (Zip Code AQI & Pollen)
# =====================================================================
def fetch_environmental_data(zip_code: str) -> dict:
    """
    Fetches local Air Quality Index (AQI) and pollen metrics by zip code.
    """
    mock_db = {
        "90210": {"aqi": 42, "pollen": "Low", "status": "Good"},
        "10001": {"aqi": 88, "pollen": "Moderate", "status": "Moderate"},
        "95204": {"aqi": 115, "pollen": "High", "status": "Unhealthy for Sensitive Groups"}
    }
    
    data = mock_db.get(zip_code, {"aqi": 55, "pollen": "Moderate", "status": "Moderate"})
    return {
        "zip_code": zip_code,
        "aqi": data["aqi"],
        "pollen_level": data["pollen"],
        "air_quality_status": data["status"]
    }


# =====================================================================
# 5. AI QUESTIONNAIRE & PATIENT TRIGGER PROFILE PIPELINE
# =====================================================================
def process_patient_questionnaire(user_response_text: str) -> dict:
    """
    Translates raw patient/parent questionnaire text into structured 
    triggers and creates a draft summary for physician review.
    """
    # Simulated Structured Output from LLM API (e.g., OpenAI / Gemini)
    extracted_triggers = []
    text_lower = user_response_text.lower()
    
    if "cleaning" in text_lower or "scent" in text_lower or "perfume" in text_lower:
        extracted_triggers.append("fragrance")
    if "bleach" in text_lower or "pool" in text_lower:
        extracted_triggers.append("sodium hypochlorite")
    if "cold" in text_lower or "weather" in text_lower:
        extracted_triggers.append("cold air")
        
    doctor_summary = f"Patient notes sensitivities triggered by: {', '.join(extracted_triggers) if extracted_triggers else 'general environmental factors'}."

    return {
        "status": "PENDING_PHYSICIAN_VERIFICATION",
        "ai_suggested_triggers": extracted_triggers,
        "doctor_summary_note": doctor_summary,
        "verified_by_doctor": False
    }


# =====================================================================
# 6. UNIFIED AEROSHIELD RISK ENGINE & TEST DEMONSTRATION
# =====================================================================
def run_aeroshield_demo():
    print("=" * 70)
    print("      AEROSHIELD COMPLETE CORE DEMONSTRATION ENGINE         ")
    print("      Slogan: 'Protecting Every Family. Empowering Every Breath.'  ")
    print("=" * 70)

    # Step A: Patient takes questionnaire
    raw_user_input = "My child wheezes whenever I use scented spray or cleaning bleach at home."
    print(f"\n[1] Onboarding Questionnaire Response Received:\n    '{raw_user_input}'")
    
    profile = process_patient_questionnaire(raw_user_input)
    print("\n[2] AI Parser Output (Pending Physician Review):")
    print(f"    - Suggested Triggers: {profile['ai_suggested_triggers']}")
    print(f"    - Draft Doctor Note:  {profile['doctor_summary_note']}")
    
    # Step B: Pediatrician approves triggers
    print("\n[3] Pediatrician Action:")
    profile["verified_by_doctor"] = True
    profile["status"] = "PHYSICIAN_VERIFIED"
    active_triggers = profile["ai_suggested_triggers"]
    print(f"    - Profile Status Updated: {profile['status']}")
    print(f"    - Locked Patient Triggers: {active_triggers}")

    # Step C: Barcode Scanning Test
    test_barcode = "5449000000996"  # Sample Barcode
    print(f"\n[4] Scanning Product Barcode ({test_barcode})...")
    scan_result = scan_product_barcode(test_barcode, custom_triggers=active_triggers)
    
    if scan_result["success"]:
        print(f"    - Product Name: {scan_result['product_name']}")
        print(f"    - Hazard Rating: {scan_result['analysis']['hazard_level']}")
        print(f"    - Matches Found: {scan_result['analysis']['detected_triggers']}")
        print(f"    - Guidance:      {scan_result['analysis']['message']}")

    # Step D: PubChem Live URL Reference Check
    test_chem = "limonene"
    print(f"\n[5] Querying NIH PubChem API for Chemical Verification ('{test_chem}')...")
    pubchem_result = check_chemical_pubchem(test_chem)
    if pubchem_result["success"]:
        print(f"    - Confirmed Chemical: {pubchem_result['chemical']}")
        print(f"    - PubChem Compound ID: {pubchem_result['cid']}")
        print(f"    - Data Source: {pubchem_result['source']}")

    # Step E: Zip Code Microclimate Check
    user_zip = "95204"
    print(f"\n[6] Environmental Air Quality & Pollen Check ({user_zip})...")
    env = fetch_environmental_data(user_zip)
    print(f"    - AQI Score: {env['aqi']} ({env['air_quality_status']})")
    print(f"    - Pollen Level: {env['pollen_level']}")
    
    print("\n" + "=" * 70)
    print("                     DEMO COMPLETE                          ")
    print("=" * 70)

if __name__ == "__main__":
    run_aeroshield_demo()
