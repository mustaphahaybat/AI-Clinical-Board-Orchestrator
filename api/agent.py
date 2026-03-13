import os
import re
import operator
from typing import Annotated, List, TypedDict, Dict
from groq import Groq
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from dotenv import load_dotenv
from tools import get_icd10_code, format_soap_template

load_dotenv()

# Groq İstemcisi Yapılandırması
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL_ID = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")

# Ajan Hafıza Yapısı (State Definition)
class AgentState(TypedDict):
    raw_text: str
    conditions: List[str]
    medications: List[Dict[str, str]]
    extractions: Annotated[List[Dict], operator.add]
    soap_draft: str
    final_note: str

# 1. Düğüm: Condition Extractor (Tıbbi Durum Çıkarıcı)
def condition_extractor(state: AgentState):
    print("--- 1. HASTALIKLAR ÇIKARILIYOR ---")
    prompt = f"""Sen uzman bir klinik veri çıkarıcısısın. 
    Aşağıdaki tıbbi metinden SADECE hastalık, tanı ve tıbbi durum isimlerini bul.
    Sonucu SADECE bir JSON array (liste) olarak dön. Ek açıklama yapma.
    
    Metin: {state['raw_text']}
    """
    response = client.chat.completions.create(model=MODEL_ID, messages=[{"role": "user", "content": prompt}])
    content = response.choices[0].message.content
    match = re.search(r"\[.*\]", content, re.DOTALL)
    conditions = eval(match.group()) if match else []
    return {"conditions": conditions}

# 2. Düğüm: Medication Extractor (İlaç Çıkarıcı)
def medication_extractor(state: AgentState):
    print("--- 2. İLAÇLAR ÇIKARILIYOR ---")
    prompt = f"""Aşağıdaki metindeki ilaçları bul. 
    Her ilaç için tam olarak şu üç alanı içeren bir JSON listesi dön: 'drug', 'dosage', 'route'.
    Örnek format: [{{"drug": "Aspirin", "dosage": "100mg", "route": "Oral"}}]
    
    Metin: {state['raw_text']}
    """
    response = client.chat.completions.create(model=MODEL_ID, messages=[{"role": "user", "content": prompt}])
    content = response.choices[0].message.content
    match = re.search(r"\[.*\]", content, re.DOTALL)
    meds = eval(match.group()) if match else []
    return {"medications": meds}

# 3. Düğüm: Condition Coder (ICD-10 Kodlayıcı)
def condition_coder(state: AgentState):
    print("--- 3. ICD-10 KODLAMA ---")
    results = []
    for cond in state["conditions"]:
        prompt = f"'{cond}' tıbbi durumu için en uygun ICD-10-CM kodunu bul. SADECE kodu yaz (Örn: I10)."
        response = client.chat.completions.create(model=MODEL_ID, messages=[{"role": "user", "content": prompt}])
        code = response.choices[0].message.content.strip().split()[0] # Sadece ilk kelimeyi al (kod)
        
        # Eğer kod çok uzunsa veya anlamsızsa fallback kullan
        if len(code) > 8 or "." not in code and len(code) > 3:
            code = get_icd10_code(cond)
            
        results.append({"chunk": cond, "entity_type": "medical_condition", "ICD10": code})
    return {"extractions": results}

# 4. Düğüm: Medication Coder (RxNorm Kodlayıcı)
def medication_coder(state: AgentState):
    print("--- 4. RxNORM KODLAMA ---")
    results = []
    for med in state["medications"]:
        chunk = f"{med['drug']} {med['dosage']} {med['route']}"
        prompt = f"'{chunk}' ilacı için RxNorm (RxCUI) kodunu bul. SADECE rakamlardan oluşan kodu yaz."
        response = client.chat.completions.create(model=MODEL_ID, messages=[{"role": "user", "content": prompt}])
        code = "".join(filter(str.isdigit, response.choices[0].message.content))
        results.append({"chunk": chunk, "entity_type": "drug", "RxNorm": code})
    return {"extractions": results}

# 5. Düğüm: SOAP Drafter (Taslak Hazırlayıcı)
def soap_drafter(state: AgentState):
    print("--- 5. SOAP NOTU HAZIRLANIYOR ---")
    
    # Extractions verisini okunabilir bir listeye çevir
    summary_list = "\n".join([f"- {e['chunk']} (Kod: {e.get('ICD10', e.get('RxNorm'))})" for e in state["extractions"]])
    
    prompt = f"""Sen profesyonel bir tıp asistanısın. SADECE TÜRKÇE konuşmalısın.
    Aşağıdaki klinik verileri kullanarak resmi bir SOAP notu hazırla. 
    İngilizce terimler (assessment, plan vb.) yerine Türkçe karşılıklarını kullan.
    
    Veriler:
    {summary_list}
    Orijinal Metin Özeti: {state['raw_text'][:500]}
    
    Format:
    S (Öznel): Hastanın hikayesi ve şikayetleri.
    O (Nesnel): Muayene ve test sonuçları.
    A (Değerlendirme): Tanılar ve analiz.
    P (Plan): İlaçlar ve takip önerileri.
    """
    response = client.chat.completions.create(model=MODEL_ID, messages=[{"role": "user", "content": prompt}])
    draft = response.choices[0].message.content
    return {"soap_draft": draft}

# --- GRAF MİMARİSİ ---
workflow = StateGraph(AgentState)

# Düğümleri ekle
workflow.add_node("condition_extractor", condition_extractor)
workflow.add_node("medication_extractor", medication_extractor)
workflow.add_node("condition_coder", condition_coder)
workflow.add_node("medication_coder", medication_coder)
workflow.add_node("soap_drafter", soap_drafter)

# Akış çizgilerini (Edges) belirle
workflow.set_entry_point("condition_extractor")
workflow.add_edge("condition_extractor", "medication_extractor")
workflow.add_edge("medication_extractor", "condition_coder")
workflow.add_edge("condition_coder", "medication_coder")
workflow.add_edge("medication_coder", "soap_drafter")
workflow.add_edge("soap_drafter", END)

# Durum kaydedici (İnsan onayı için şart)
memory = MemorySaver()

# Grafı derle (DURAKLATMA NOKTASI: soap_drafter)
app = workflow.compile(checkpointer=memory, interrupt_after=["soap_drafter"])