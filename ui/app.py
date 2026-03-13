import streamlit as st
import requests
import os

# Sayfa yapılandırması
st.set_page_config(page_title="Advanced Clinical Agent", layout="wide", page_icon="🩺")

# API URL Ayarı
API_URL = os.getenv("API_URL", "http://localhost:8000")

# Oturum Durumu Yönetimi
if "workflow_status" not in st.session_state:
    st.session_state.workflow_status = "idle"
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None
if "data" not in st.session_state:
    st.session_state.data = None

st.title("🩺 Advanced Clinical Document Processor")
st.sidebar.header("İş Akışı Kontrolü")

# ---------------------------------------------------------
# 1. DURUM: IDLE (Dosya Seçimi veya Yükleme)
# ---------------------------------------------------------
if st.session_state.workflow_status == "idle":
    st.subheader("Hastalık Notlarını Hazırlayın")
    
    tab1, tab2 = st.tabs(["📁 Veri Klasöründen Seç", "📤 Yeni Dosya Yükle"])
    
    with tab1:
        try:
            # API'den dosya listesini al
            files_res = requests.get(f"{API_URL}/files", timeout=5)
            available_files = files_res.json().get("files", [])
            
            if available_files:
                selected_files = []
                for f in available_files:
                    if st.checkbox(f, key=f"check_{f}"):
                        selected_files.append(f)
                
                if st.button("Seçili Dosyaları İşle", type="primary"):
                    if not selected_files:
                        st.warning("Lütfen en az bir dosya seçin.")
                    else:
                        with st.spinner("Analiz ediliyor ve duraklatma noktasına ilerleniyor..."):
                            try:
                                res = requests.post(f"{API_URL}/process-storage", 
                                                 json={"filenames": selected_files}, 
                                                 timeout=30)
                                if res.status_code == 200:
                                    st.session_state.data = res.json()
                                    st.session_state.thread_id = st.session_state.data["thread_id"]
                                    st.session_state.workflow_status = "awaiting_approval"
                                    st.rerun()
                                else:
                                    st.error(f"API Hatası ({res.status_code}): {res.text}")
                            except Exception as e:
                                st.error(f"Bağlantı Hatası: {str(e)}")
            else:
                st.info("Data klasöründe işlenecek dosya bulunamadı.")
        except Exception as e:
            st.error(f"API Sunucusuna ulaşılamıyor. Lütfen Docker konteynerlerini kontrol edin.")

    with tab2:
        uploaded_file = st.file_uploader("PDF, TXT veya CSV yükleyin", type=["pdf", "txt", "csv"])
        if st.button("Yükle ve İşle"):
            if uploaded_file:
                with st.spinner("Dosya yükleniyor ve işleniyor..."):
                    try:
                        # 1. Dosyayı Yükle
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                        requests.post(f"{API_URL}/upload", files=files, timeout=10)
                        
                        # 2. Dosyayı İşle
                        proc_res = requests.post(f"{API_URL}/process-storage", 
                                              json={"filenames": [uploaded_file.name]}, 
                                              timeout=30)
                        if proc_res.status_code == 200:
                            st.session_state.data = proc_res.json()
                            st.session_state.thread_id = st.session_state.data["thread_id"]
                            st.session_state.workflow_status = "awaiting_approval"
                            st.rerun()
                        else:
                            st.error("Dosya işlenirken bir hata oluştu.")
                    except Exception as e:
                        st.error(f"İşlem sırasında hata: {str(e)}")
            else:
                st.warning("Lütfen önce bir dosya seçin.")

# ---------------------------------------------------------
# 2. DURUM: AWAITING APPROVAL (İnsan Denetimi Kapısı)
# ---------------------------------------------------------
elif st.session_state.workflow_status == "awaiting_approval":
    st.info("✨ Analiz tamamlandı. Lütfen taslağı kontrol edip onaylayın.")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("### 📝 SOAP Notu Taslağı (Düzenlenebilir)")
        # Taslağı metin alanı içine al
        current_draft = st.session_state.data.get("soap_draft", "")
        updated_note = st.text_area("Doktor Düzenlemesi:", value=current_draft, height=500)
        
        if st.button("Onayla ve Süreci Tamamla", type="primary"):
            with st.spinner("Final notu oluşturuluyor..."):
                try:
                    res = requests.post(f"{API_URL}/approve", json={
                        "thread_id": st.session_state.thread_id,
                        "updated_soap": updated_note
                    }, timeout=20)
                    if res.status_code == 200:
                        st.session_state.data["final_soap_note"] = res.json()["final_soap_note"]
                        st.session_state.workflow_status = "completed"
                        st.rerun()
                    else:
                        st.error("Onaylama işlemi başarısız oldu.")
                except Exception as e:
                    st.error(f"Onay hatası: {str(e)}")

    with col2:
        st.markdown("### 🔍 Çıkarılan Tıbbi Veriler")
        st.caption("ICD-10 ve RxNorm Kodları")
        st.json(st.session_state.data.get("extractions", []))

# ---------------------------------------------------------
# 3. DURUM: COMPLETED (Final Rapor)
# ---------------------------------------------------------
elif st.session_state.workflow_status == "completed":
    st.success("✅ İş Akışı Başarıyla Tamamlandı.")
    
    st.markdown("---")
    st.markdown("### 📜 Final İmzalı SOAP Notu")
    st.markdown(st.session_state.data.get("final_soap_note", "Not bulunamadı."))
    st.markdown("---")
    
    if st.button("🔄 Yeni Hasta / Dosya Başlat"):
        # Durumu tamamen sıfırla
        st.session_state.workflow_status = "idle"
        st.session_state.thread_id = None
        st.session_state.data = None
        st.rerun()