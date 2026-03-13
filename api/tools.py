def get_icd10_code(condition: str) -> str:
    # LLM'den gelen metni temizle (boşluklar ve küçük harf)
    clean_condition = condition.strip().lower()
    
    # Basit bir fallback sözlüğü
    fallback = {
        "hypertension": "I10",
        "diabetes": "E11.9",
        "fatigue": "R53.83",
        "weight gain": "R63.5",
        "cold intolerance": "R68.8",
        "hypothyroidism": "E03.9",
        "obesity": "E66.9",
        "migraine": "G43.909"
    }
    
    # Tam eşleşme yoksa "anahtar kelime" içeren bir eşleşme ara
    for key in fallback:
        if key in clean_condition:
            return fallback[key]
            
    return fallback.get(clean_condition, "N/A")

def format_soap_template(subjective, objective, assessment, plan):
    # .strip() kullanarak metinlerin başındaki/sonundaki boşlukları temizleriz
    return f"""
### **S (Subjective)**
{subjective.strip()}

### **O (Objective)**
{objective.strip()}

### **A (Assessment)**
{assessment.strip()}

### **P (Plan)**
{plan.strip()}
"""