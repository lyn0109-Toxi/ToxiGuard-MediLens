from __future__ import annotations

# Mobile search release 2026-12-10: bilingual names, stable search navigation and consistent diet settings.

import json
import ssl
import urllib.parse
import urllib.request
from base64 import b64encode
from pathlib import Path
from typing import Any

import certifi
import streamlit as st
from legacy_safety_ui import install_legacy_style, render_legacy_icon
from medilens_identity import APP_NAME, APP_FULL_NAME


ASSET_DIR = Path(__file__).parent / "assets"


st.set_page_config(
    page_title=f"{APP_NAME} · {APP_FULL_NAME} | ToxiGuard",
    page_icon="TG",
    layout="wide",
    initial_sidebar_state="auto",
)


UI = {
    "ko": {
        "language": "언어",
        "search": "약 이름",
        "search_help": "브랜드명, 성분명, 한국어 별칭으로 검색할 수 있습니다.",
        "context": "내 상황",
        "sources": "공식 데이터 기준",
        "source_note": "모든 조언은 Advice -> Evidence -> Source 흐름으로 추적됩니다.",
        "top_eyebrow": "Medication safety snapshot",
        "top_title": "복용 전 10초 체크",
        "top_copy": "긴 레이블을 음식, 환경, 부작용, 근거 중심으로 다시 정리합니다.",
        "active_ingredient": "활성 성분",
        "concept": "표준 개념",
        "product": "제품",
        "precheck": "복용 전 확인",
        "evidence_flow": "근거 흐름",
        "side_effects": "부작용 비주얼",
        "side_effect_gallery": "부작용 이미지 한눈에 보기",
        "side_effect_gallery_copy": "장기와 증상 이미지를 먼저 보고, 위험 신호는 바로 확인하세요.",
        "avoid": "피하거나 확인할 음식/조건",
        "evidence": "근거",
        "advice": "조언",
        "source": "출처",
        "common": "흔함",
        "caution_tab": "주의",
        "urgent_tab": "위험 신호",
        "view_source": "원문 보기",
        "based_on": "기준",
        "label_verified": "레이블 확인됨",
        "search_results": "검색 결과",
        "sample_result": "샘플 데이터",
        "official_result": "공식 소스 조회 결과",
        "try_openfda": "공식 레이블 조회",
        "openfda_button": "공식 소스 조회",
        "openfda_hint": "브랜드명/성분명/활성성분을 openFDA Drug Label에서 순차 검색합니다.",
        "official_searching": "공식 소스에서 약 정보를 찾는 중입니다.",
        "refresh_official": "공식 소스 다시 조회",
        "no_query": "검색어를 입력하세요.",
        "lookup_failed": "openFDA 조회에 실패했습니다. 샘플 약으로 먼저 확인해 주세요.",
        "lookup_empty": "공식 레이블 결과를 찾지 못했습니다.",
        "external_loaded": "공식 레이블 결과를 사용 중입니다.",
        "search_not_found": "샘플과 공식 소스에서 결과를 찾지 못했습니다. 영문 성분명 또는 브랜드명으로 다시 검색해 주세요.",
        "source_lookup_caption": "샘플에 없는 약은 FDA 레이블 기반 결과를 자동으로 시도합니다.",
        "disclaimer": "이 앱은 공식 레이블을 쉽게 읽도록 돕는 프로토타입이며, 진단/처방/응급 판단을 대신하지 않습니다.",
        "risk_low": "낮은 주의",
        "risk_mid": "주의 필요",
        "risk_high": "피해야 할 항목 있음",
        "risk_urgent": "위험 신호 포함",
        "overview_title": "한눈에 보는 안전 결과",
        "overview_copy": "복용 전 체크, 피하거나 확인할 항목, 근거 연결 상태를 시각적으로 요약합니다.",
        "risk_meter": "위험도 미터",
        "precheck_count": "복용 전 체크",
        "avoid_count": "피하기/확인",
        "evidence_count": "근거 링크",
        "context_match": "내 상황 관련",
        "severity_distribution": "위험 신호 분포",
        "source_coverage": "조언-근거 연결",
        "context_none": "상황을 선택하면 관련 경고가 더 강하게 표시됩니다.",
        "context_selected": "선택한 상황",
        "items": "개",
        "image_map": "이미지 체크맵",
        "image_map_copy": "약과 음식/조건 조합을 그림으로 먼저 보고, 필요한 항목만 빠르게 확인하세요.",
        "action_board": "복용 전 행동 카드",
        "action_board_copy": "피할 항목, 지켜볼 증상, 확인할 질문을 나눠 봅니다.",
        "action_avoid": "지금 피하기",
        "action_watch": "증상 관찰",
        "action_ask": "약사 확인",
        "personal_items": "함께 먹는 약/음식",
        "personal_items_help": "다른 약, 영양제, 음식/음료를 쉼표로 입력하세요.",
        "personal_matches": "내 입력과 맞는 경고",
        "personal_no_matches": "직접 맞는 경고를 찾지 못했습니다.",
        "matched_input": "입력",
        "dur_review": "DUR식 처방 검토",
        "dur_review_copy": "스마트DUR+의 공개 설명처럼 용량, 중복, 상호작용, 연령, 임신/수유, 음식, 복용기간을 한 번에 점검합니다.",
        "dur_pass": "확인됨",
        "dur_review_needed": "확인 필요",
        "dur_caution": "주의",
        "dur_avoid": "피하기",
        "dur_dose": "용량 적정성",
        "dur_duplicate": "치료군/성분 중복",
        "dur_interaction": "약물상호작용",
        "dur_age": "연령대 주의",
        "dur_pregnancy": "임신/수유",
        "dur_food": "주의 음식물",
        "dur_duration": "복용기간",
        "age_group": "연령대",
        "age_adult": "성인",
        "age_child": "소아",
        "age_elderly": "고령자",
        "duration_days": "복용 예정 기간(일)",
        "duration_help": "알 수 없으면 0으로 두세요. 레이블의 복용기간 관련 문구 확인에 사용합니다.",
        "dose_review_body": "실제 1일 용량/횟수 입력이 없어 원문 레이블 또는 처방전 기준 확인이 필요합니다.",
        "duplicate_clear_body": "입력한 함께 먹는 약에서 직접적인 중복 경고를 찾지 못했습니다.",
        "interaction_clear_body": "입력한 함께 먹는 약/음식에서 직접적인 상호작용 경고를 찾지 못했습니다.",
        "age_adult_body": "성인 기준으로 별도 연령 경고를 추가하지 않았습니다.",
        "age_review_body": "소아 또는 고령자는 용량, 금기, 주의사항을 원문 레이블로 다시 확인하세요.",
        "pregnancy_clear_body": "임신/수유 상황을 선택하지 않았습니다.",
        "pregnancy_review_body": "임신/수유 상황은 처방자 또는 약사 확인이 필요합니다.",
        "food_body": "피하거나 확인할 음식/조건이 레이블 기반 카드에 표시됩니다.",
        "duration_empty_body": "복용기간을 입력하면 기간 관련 확인 카드로 표시합니다.",
        "duration_review_body": "입력한 복용기간을 기준으로 원문 레이블의 duration/stop-use 문구를 확인하세요.",
        "smartdur_lens": "스마트DUR+식 복약 렌즈",
        "smartdur_lens_copy": "처방전/함께 먹는 항목을 기준으로 용량, 중복, 상호작용, 연령, 임신/수유, 음식, 복용기간을 한 화면에서 판정합니다.",
        "smartdur_reference": "SmartDUR+ 공개 설명의 점검축을 참고해 환자용 화면으로 재구성했습니다.",
        "rx_items": "처방전/복약 리스트",
        "rx_items_help": "처방전 약 이름, 성분명, 복용 중인 약을 줄바꿈이나 쉼표로 입력하세요.",
        "rx_items_placeholder": "예: warfarin, aspirin, ibuprofen",
        "rx_snapshot": "입력 기반 처방 스냅샷",
        "rx_input_count": "인식 항목",
        "rx_signal_count": "검토 신호",
        "rx_avoid_count": "피하기 판정",
        "rx_no_input": "약 이름 검색과 함께 먹는 항목을 입력하면 처방 단위 검토가 더 구체화됩니다.",
        "rx_recognized": "인식된 약/음식",
        "rx_not_medical_scan": "이미지 OCR은 아직 연결하지 않았고, 입력 텍스트와 공식 레이블 근거로 판정합니다.",
        "clinical_path": "검토 흐름",
        "clinical_path_copy": "처방 입력 -> DUR 항목 -> 행동 카드 -> 원문 근거 순서로 확인합니다.",
        "step_label_source": "처방/입력",
        "step_label_screening": "DUR 검토",
        "step_label_action": "행동 카드",
        "step_label_evidence": "원문 근거",
        "screening_findings": "처방 검토 발견사항",
        "screening_clear": "현재 입력에서 직접적인 고위험 조합은 찾지 못했습니다.",
        "finding_basis": "판정 기준",
    },
    "en": {
        "language": "Language",
        "search": "Medication name",
        "search_help": "Search by brand, generic name, or Korean alias.",
        "context": "My context",
        "sources": "Official data basis",
        "source_note": "Every recommendation is traceable through Advice -> Evidence -> Source.",
        "top_eyebrow": "Medication safety snapshot",
        "top_title": "10-second pre-dose check",
        "top_copy": "Long labels are reorganized around food, environment, side effects, and evidence.",
        "active_ingredient": "Active ingredient",
        "concept": "Standard concept",
        "product": "Product",
        "precheck": "Before you take it",
        "evidence_flow": "Evidence flow",
        "side_effects": "Side-effect view",
        "side_effect_gallery": "Side effects at a glance",
        "side_effect_gallery_copy": "Scan organ and symptom images first, then check red flags.",
        "avoid": "Foods / conditions to avoid or check",
        "evidence": "Evidence",
        "advice": "Advice",
        "source": "Source",
        "common": "Common",
        "caution_tab": "Caution",
        "urgent_tab": "Red flags",
        "view_source": "View source",
        "based_on": "based on",
        "label_verified": "Label verified",
        "search_results": "Search results",
        "sample_result": "Sample data",
        "official_result": "Official source result",
        "try_openfda": "Official label lookup",
        "openfda_button": "Search official sources",
        "openfda_hint": "Searches openFDA Drug Label by brand, generic, active ingredient, and product text.",
        "official_searching": "Searching official sources for this medication.",
        "refresh_official": "Refresh official source",
        "no_query": "Enter a search term.",
        "lookup_failed": "openFDA lookup failed. Try a sample medication first.",
        "lookup_empty": "No official label result found.",
        "external_loaded": "Using the official label result.",
        "search_not_found": "No result found in samples or official sources. Try an English generic or brand name.",
        "source_lookup_caption": "Medications outside the samples are automatically checked against FDA label data.",
        "disclaimer": "This prototype helps make official labels easier to read. It does not replace diagnosis, prescribing, or emergency judgment.",
        "risk_low": "Low attention",
        "risk_mid": "Caution needed",
        "risk_high": "Avoidance item found",
        "risk_urgent": "Red flag included",
        "overview_title": "Visual safety overview",
        "overview_copy": "A quick visual summary of pre-dose checks, avoid/check items, and evidence coverage.",
        "risk_meter": "Risk meter",
        "precheck_count": "Pre-dose checks",
        "avoid_count": "Avoid/check",
        "evidence_count": "Evidence links",
        "context_match": "Context-related",
        "severity_distribution": "Signal distribution",
        "source_coverage": "Advice-evidence links",
        "context_none": "Choose your context to highlight relevant warnings.",
        "context_selected": "Selected context",
        "items": "items",
        "image_map": "Image-first check map",
        "image_map_copy": "Scan the medicine-food/context cards first, then read only the items that matter.",
        "action_board": "Pre-dose action cards",
        "action_board_copy": "Separate what to avoid, what to watch, and what to ask.",
        "action_avoid": "Avoid now",
        "action_watch": "Watch symptoms",
        "action_ask": "Ask pharmacist",
        "personal_items": "Meds / foods with this",
        "personal_items_help": "Enter other medicines, supplements, foods, or drinks separated by commas.",
        "personal_matches": "Warnings matched to my input",
        "personal_no_matches": "No direct warning matched your input yet.",
        "matched_input": "Input",
        "dur_review": "DUR-style prescription review",
        "dur_review_copy": "Like the public SmartDUR+ description, this checks dose, duplication, interactions, age, pregnancy/breastfeeding, food, and duration at once.",
        "dur_pass": "Checked",
        "dur_review_needed": "Review",
        "dur_caution": "Caution",
        "dur_avoid": "Avoid",
        "dur_dose": "Dose appropriateness",
        "dur_duplicate": "Therapeutic duplication",
        "dur_interaction": "Drug interactions",
        "dur_age": "Age-related caution",
        "dur_pregnancy": "Pregnancy / breastfeeding",
        "dur_food": "Food cautions",
        "dur_duration": "Treatment duration",
        "age_group": "Age group",
        "age_adult": "Adult",
        "age_child": "Child",
        "age_elderly": "Older adult",
        "duration_days": "Planned duration (days)",
        "duration_help": "Leave 0 if unknown. Used to highlight duration-related label checks.",
        "dose_review_body": "Actual daily dose/frequency is not entered, so source-label or prescription review is needed.",
        "duplicate_clear_body": "No direct duplicate-therapy warning matched the entered items.",
        "interaction_clear_body": "No direct interaction warning matched the entered medicines or foods.",
        "age_adult_body": "No extra age caution was added for adult context.",
        "age_review_body": "For children or older adults, review dose, contraindications, and cautions in the source label.",
        "pregnancy_clear_body": "Pregnancy/breastfeeding context was not selected.",
        "pregnancy_review_body": "Pregnancy/breastfeeding context needs prescriber or pharmacist review.",
        "food_body": "Foods or conditions to avoid/check appear in the label-based cards.",
        "duration_empty_body": "Enter a planned duration to surface duration-related review.",
        "duration_review_body": "Use the entered duration to review duration or stop-use wording in the source label.",
        "smartdur_lens": "SmartDUR+ style medication lens",
        "smartdur_lens_copy": "Checks dose, duplication, interactions, age, pregnancy/breastfeeding, food, and duration from the prescription and entered co-use items.",
        "smartdur_reference": "Adapted into a patient-facing screen from the public SmartDUR+ review categories.",
        "rx_items": "Prescription / medication list",
        "rx_items_help": "Enter prescription medicines, generic names, or current medicines separated by line breaks or commas.",
        "rx_items_placeholder": "Example: warfarin, aspirin, ibuprofen",
        "rx_snapshot": "Input-based prescription snapshot",
        "rx_input_count": "Recognized items",
        "rx_signal_count": "Review signals",
        "rx_avoid_count": "Avoid findings",
        "rx_no_input": "Add medication or food items to make prescription-level review more specific.",
        "rx_recognized": "Recognized meds / foods",
        "rx_not_medical_scan": "Image OCR is not connected yet; this prototype uses entered text and official-label evidence.",
        "clinical_path": "Review flow",
        "clinical_path_copy": "Prescription input -> DUR checks -> action cards -> source evidence.",
        "step_label_source": "Prescription/input",
        "step_label_screening": "DUR review",
        "step_label_action": "Action cards",
        "step_label_evidence": "Source evidence",
        "screening_findings": "Prescription review findings",
        "screening_clear": "No direct high-risk combination was found from the current input.",
        "finding_basis": "Basis",
    },
}


CONTEXTS = [
    {
        "id": "alcohol",
        "label": {"ko": "술/음주 예정", "en": "Alcohol planned"},
        "note": {"ko": "알코올 관련 경고 우선 표시", "en": "Prioritize alcohol-related warnings"},
    },
    {
        "id": "driving",
        "label": {"ko": "운전/기계 조작", "en": "Driving / machinery"},
        "note": {"ko": "졸림, 어지러움 조언 강조", "en": "Highlight drowsiness and dizziness advice"},
    },
    {
        "id": "pregnancy",
        "label": {"ko": "임신/수유", "en": "Pregnancy / breastfeeding"},
        "note": {"ko": "전문가 확인 필요 항목 표시", "en": "Show items needing professional review"},
    },
    {
        "id": "sun",
        "label": {"ko": "햇빛 노출 많음", "en": "High sun exposure"},
        "note": {"ko": "광과민성 관련 조건 확인", "en": "Check photosensitivity-related conditions"},
    },
    {
        "id": "supplements",
        "label": {"ko": "영양제/제산제 복용", "en": "Supplements / antacids"},
        "note": {"ko": "칼슘, 철분, 마그네슘 간격 확인", "en": "Check calcium, iron, and magnesium spacing"},
    },
    {
        "id": "other_meds",
        "label": {"ko": "다른 약 함께 복용", "en": "Taking other medicines"},
        "note": {"ko": "상호작용 가능성 우선 확인", "en": "Prioritize possible interactions"},
    },
]


SEVERITY = {
    "info": {"ko": "정보", "en": "Info", "score": 1, "class": "info"},
    "caution": {"ko": "주의", "en": "Caution", "score": 2, "class": "caution"},
    "avoid": {"ko": "피하기", "en": "Avoid", "score": 3, "class": "avoid"},
    "urgent": {"ko": "위험 신호", "en": "Red flag", "score": 4, "class": "urgent"},
}

SEVERITY_ICONS = {
    "info": ":material/info:",
    "caution": ":material/report:",
    "avoid": ":material/block:",
    "urgent": ":material/emergency_home:",
}

SEVERITY_COLORS = {
    "info": "blue",
    "caution": "orange",
    "avoid": "red",
    "urgent": "red",
}

VISUAL_IMAGE_RULES = [
    (("prescription", "rx list", "처방전", "복약 리스트"), "prescription.svg"),
    (("fruit juice", "juice", "transporters", "orange", "apple", "과일주스", "오렌지", "사과"), "fruit_juice.svg"),
    (("grapefruit", "cyp3a4", "자몽"), "grapefruit.svg"),
    (("vitamin k", "leafy", "greens", "kale", "spinach", "케일", "시금치", "녹색 잎채소"), "leafy_greens.svg"),
    (("tyramine", "cheese", "aged cheese", "치즈", "티라민"), "cheese.svg"),
    (("milk", "dairy", "우유", "유제품"), "milk.svg"),
    (("coffee", "caffeine", "카페인", "커피"), "coffee.svg"),
    (("alcohol", "음주", "술"), "alcohol.svg"),
    (("antacid", "magnesium", "calcium", "iron", "mineral", "absorption", "제산제", "미네랄"), "antacid.svg"),
    (("pregnancy", "breastfeeding", "lactation", "임신", "수유"), "pregnancy.svg"),
    (("driving", "machinery", "dizziness", "drowsiness", "dizzy", "운전", "기계", "어지러움", "졸림"), "driving.svg"),
    (("sun", "sunlight", "photosensitivity", "햇빛", "광과민"), "sun.svg"),
    (("liver", "jaundice", "dark urine", "황달", "진한 소변"), "liver.svg"),
    (("muscle", "myopathy", "rhabdomyolysis", "근육", "힘 빠짐"), "muscle.svg"),
    (("allergy", "allergic", "breathing", "face", "lip", "호흡곤란", "얼굴", "입술", "알레르기"), "allergy.svg"),
    (("blood pressure", "hypertension", "swelling", "edema", "혈압", "부종"), "blood_pressure.svg"),
    (("headache", "두통"), "headache.svg"),
    (("black stools", "vomiting blood", "gi bleeding", "stomach bleeding", "severe abdominal pain", "검은변", "토혈", "위장 출혈", "심한 복통"), "stomach_bleeding.svg"),
    (("bleeding", "bruising", "bruise", "nosebleeds", "gum bleeding", "blood in urine", "출혈", "멍", "코피", "잇몸 출혈", "피 섞인 소변", "inr"), "bleeding.svg"),
    (("heartburn", "stomach discomfort", "abdominal", "nausea", "constipation", "속쓰림", "위 불편감", "복부", "메스꺼움", "변비"), "digestive.svg"),
    (("nsaid", "duplicate", "interaction", "interacting", "ibuprofen", "aspirin", "other medicines", "병용", "중복", "상호작용", "다른 약"), "med_interaction.svg"),
]

PERSONAL_TOKEN_ALIASES = {
    "grapefruit": ("grapefruit", "자몽", "cyp3a4"),
    "자몽": ("grapefruit", "자몽", "cyp3a4"),
    "orange juice": ("orange", "juice", "transporters", "오렌지"),
    "apple juice": ("apple", "juice", "transporters", "사과"),
    "과일주스": ("fruit juice", "juice", "transporters", "과일주스"),
    "술": ("alcohol", "음주", "술"),
    "alcohol": ("alcohol", "음주", "술"),
    "aspirin": ("aspirin", "아스피린", "nsaid", "duplicate"),
    "아스피린": ("aspirin", "아스피린", "nsaid", "duplicate"),
    "ibuprofen": ("ibuprofen", "이부프로펜", "nsaid", "duplicate"),
    "이부프로펜": ("ibuprofen", "이부프로펜", "nsaid", "duplicate"),
    "calcium": ("calcium", "antacid", "mineral", "칼슘", "제산제"),
    "magnesium": ("magnesium", "antacid", "mineral", "마그네슘", "제산제"),
    "iron": ("iron", "mineral", "철분", "미네랄"),
    "antacid": ("antacid", "magnesium", "aluminum", "제산제"),
    "제산제": ("antacid", "magnesium", "aluminum", "제산제"),
    "milk": ("milk", "dairy", "우유", "유제품"),
    "우유": ("milk", "dairy", "우유", "유제품"),
    "cheese": ("cheese", "tyramine", "치즈", "티라민"),
    "치즈": ("cheese", "tyramine", "치즈", "티라민"),
    "coffee": ("coffee", "caffeine", "커피", "카페인"),
    "커피": ("coffee", "caffeine", "커피", "카페인"),
    "kale": ("vitamin k", "leafy", "greens", "kale", "케일"),
    "spinach": ("vitamin k", "leafy", "greens", "spinach", "시금치"),
    "clarithromycin": ("clarithromycin", "antibiotic", "antibiotics", "항생제"),
    "erythromycin": ("erythromycin", "antibiotic", "antibiotics", "항생제"),
    "itraconazole": ("itraconazole", "antifungal", "antifungals", "항진균제"),
    "ketoconazole": ("ketoconazole", "antifungal", "antifungals", "항진균제"),
    "antibiotic": ("antibiotic", "antibiotics", "항생제"),
    "antifungal": ("antifungal", "antifungals", "항진균제"),
}


INTAKE_TOKEN_GROUPS = [
    {
        "canonical": "warfarin",
        "label": {"ko": "와파린", "en": "Warfarin"},
        "aliases": ("warfarin", "coumadin", "jantoven", "와파린", "쿠마딘"),
        "classes": ("anticoagulant", "high_alert"),
        "image": "bleeding.svg",
    },
    {
        "canonical": "ibuprofen",
        "label": {"ko": "이부프로펜", "en": "Ibuprofen"},
        "aliases": ("ibuprofen", "advil", "motrin", "이부프로펜"),
        "classes": ("nsaid", "pain"),
        "image": "stomach_bleeding.svg",
    },
    {
        "canonical": "aspirin",
        "label": {"ko": "아스피린", "en": "Aspirin"},
        "aliases": ("aspirin", "아스피린"),
        "classes": ("nsaid", "antiplatelet"),
        "image": "med_interaction.svg",
    },
    {
        "canonical": "simvastatin",
        "label": {"ko": "심바스타틴", "en": "Simvastatin"},
        "aliases": ("simvastatin", "zocor", "심바스타틴", "스타틴"),
        "classes": ("statin", "cyp3a4_substrate"),
        "image": "muscle.svg",
    },
    {
        "canonical": "fexofenadine",
        "label": {"ko": "펙소페나딘", "en": "Fexofenadine"},
        "aliases": ("fexofenadine", "allegra", "펙소페나딘", "알레그라"),
        "classes": ("antihistamine", "transporter_substrate"),
        "image": "fruit_juice.svg",
    },
    {
        "canonical": "pseudoephedrine",
        "label": {"ko": "슈도에페드린", "en": "Pseudoephedrine"},
        "aliases": ("pseudoephedrine", "sudafed", "슈도에페드린", "수도에페드린"),
        "classes": ("decongestant", "stimulant"),
        "image": "blood_pressure.svg",
    },
    {
        "canonical": "clarithromycin",
        "label": {"ko": "클래리스로마이신", "en": "Clarithromycin"},
        "aliases": ("clarithromycin", "클래리스로마이신"),
        "classes": ("antibiotic", "cyp3a4_inhibitor"),
        "image": "med_interaction.svg",
    },
    {
        "canonical": "erythromycin",
        "label": {"ko": "에리스로마이신", "en": "Erythromycin"},
        "aliases": ("erythromycin", "에리스로마이신"),
        "classes": ("antibiotic", "cyp3a4_inhibitor"),
        "image": "med_interaction.svg",
    },
    {
        "canonical": "azole_antifungal",
        "label": {"ko": "아졸계 항진균제", "en": "Azole antifungal"},
        "aliases": ("ketoconazole", "itraconazole", "azole", "항진균제", "케토코나졸", "이트라코나졸"),
        "classes": ("antifungal", "cyp3a4_inhibitor"),
        "image": "med_interaction.svg",
    },
    {
        "canonical": "grapefruit",
        "label": {"ko": "자몽", "en": "Grapefruit"},
        "aliases": ("grapefruit", "자몽"),
        "classes": ("food", "cyp3a4_inhibitor"),
        "image": "grapefruit.svg",
    },
    {
        "canonical": "fruit_juice",
        "label": {"ko": "과일주스", "en": "Fruit juice"},
        "aliases": ("fruit juice", "orange juice", "apple juice", "juice", "오렌지", "사과", "과일주스"),
        "classes": ("food", "transporter_inhibitor"),
        "image": "fruit_juice.svg",
    },
    {
        "canonical": "alcohol",
        "label": {"ko": "술/알코올", "en": "Alcohol"},
        "aliases": ("alcohol", "술", "음주", "wine", "beer"),
        "classes": ("condition", "alcohol"),
        "image": "alcohol.svg",
    },
    {
        "canonical": "antacid",
        "label": {"ko": "제산제/미네랄", "en": "Antacid / minerals"},
        "aliases": ("antacid", "calcium", "magnesium", "iron", "제산제", "칼슘", "마그네슘", "철분"),
        "classes": ("supplement", "antacid", "mineral"),
        "image": "antacid.svg",
    },
    {
        "canonical": "dairy",
        "label": {"ko": "우유/유제품", "en": "Milk / dairy"},
        "aliases": ("milk", "dairy", "우유", "유제품"),
        "classes": ("food", "dairy"),
        "image": "milk.svg",
    },
    {
        "canonical": "coffee",
        "label": {"ko": "커피/카페인", "en": "Coffee / caffeine"},
        "aliases": ("coffee", "caffeine", "커피", "카페인"),
        "classes": ("food", "caffeine"),
        "image": "coffee.svg",
    },
    {
        "canonical": "leafy_greens",
        "label": {"ko": "녹색 잎채소", "en": "Leafy greens"},
        "aliases": ("leafy greens", "kale", "spinach", "vitamin k", "케일", "시금치", "비타민 k", "녹색 잎채소"),
        "classes": ("food", "vitamin_k"),
        "image": "leafy_greens.svg",
    },
]


SOURCE_LINKS = {
    "rxnorm": "https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html",
    "openfda": "https://open.fda.gov/apis/drug/label/",
    "dailymed": "https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm",
    "grapefruit": "https://www.fda.gov/consumers/consumer-updates/grapefruit-juice-and-some-drugs-dont-mix",
    "nsaid_pregnancy": "https://www.fda.gov/drugs/drug-safety-and-availability/fda-recommends-avoiding-use-nsaids-pregnancy-20-weeks-or-later-because-they-can-result-low-amniotic",
}

OPENFDA_SEARCH_FIELDS = [
    "openfda.brand_name",
    "openfda.generic_name",
    "openfda.substance_name",
    "active_ingredient",
    "spl_product_data_elements",
]

HTTPS_CONTEXT = ssl.create_default_context(cafile=certifi.where())

QUERY_ALIASES = {
    "아스피린": "aspirin",
    "타이레놀": "tylenol",
    "아세트아미노펜": "acetaminophen",
    "메트포르민": "metformin",
    "메트포민": "metformin",
    "심바스타틴": "simvastatin",
    "와파린": "warfarin",
    "알레그라": "allegra",
    "펙소페나딘": "fexofenadine",
    "이부프로펜": "ibuprofen",
}


def official_query(query: str) -> str:
    cleaned = query.strip()
    return QUERY_ALIASES.get(normalize(cleaned), cleaned)


SAMPLE_DRUGS = [
    {
        "id": "simvastatin",
        "name": "Simvastatin",
        "aliases": ["zocor", "simvastatin", "심바스타틴", "스타틴"],
        "active": "simvastatin",
        "concept": {"ko": "RxCUI 후보: 36567", "en": "RxCUI candidate: 36567"},
        "product": "Tablet, oral",
        "status": {"ko": "샘플 레이블", "en": "Sample label"},
        "label_date": {"ko": "DailyMed/openFDA 레이블 기반", "en": "Based on DailyMed/openFDA labels"},
        "summary": {
            "ko": "콜레스테롤을 낮추는 스타틴 계열 약물입니다. 자몽, 알코올, 근육 증상, 병용 약물 확인이 핵심입니다.",
            "en": "A statin used to lower cholesterol. Key checks include grapefruit, alcohol, muscle symptoms, and interacting medicines.",
        },
        "prechecks": [
            {
                "title": {"ko": "자몽과 자몽주스 피하기", "en": "Avoid grapefruit and grapefruit juice"},
                "body": {
                    "ko": "자몽은 일부 스타틴의 체내 농도를 높여 근육 및 간 관련 부작용 위험을 키울 수 있습니다.",
                    "en": "Grapefruit can increase exposure to some statins and may raise muscle- and liver-related side-effect risk.",
                },
                "severity": "avoid",
                "context": [],
                "source": "simvastatin-grapefruit",
                "image": "grapefruit.svg",
            },
            {
                "title": {"ko": "설명되지 않는 근육 통증은 즉시 확인", "en": "Check unexplained muscle pain promptly"},
                "body": {
                    "ko": "근육 통증, 힘 빠짐, 발열, 어두운 소변이 함께 나타나면 빠르게 의료진에게 연락하세요.",
                    "en": "Contact a clinician promptly if muscle pain or weakness occurs with fever or dark urine.",
                },
                "severity": "urgent",
                "context": [],
                "source": "simvastatin-muscle",
                "image": "muscle.svg",
            },
            {
                "title": {"ko": "다른 항생제/항진균제 병용 확인", "en": "Check antibiotics and antifungals"},
                "body": {
                    "ko": "상호작용 약물이 있으면 혈중 농도가 올라갈 수 있어 약사 확인이 필요합니다.",
                    "en": "Interacting medicines may increase blood levels, so pharmacist review is important.",
                },
                "severity": "caution",
                "context": ["other_meds"],
                "source": "simvastatin-interactions",
            },
        ],
        "avoid": [
            {
                "title": {"ko": "자몽/자몽주스", "en": "Grapefruit / grapefruit juice"},
                "body": {"ko": "복용 기간 중 피해야 할 항목으로 우선 표시합니다.", "en": "Flagged as an item to avoid during treatment."},
                "severity": "avoid",
                "tags": ["food", "CYP3A4"],
                "image": "grapefruit.svg",
            },
            {
                "title": {"ko": "과도한 음주", "en": "Heavy alcohol use"},
                "body": {"ko": "간 관련 위험을 키울 수 있어 음주 습관이 있으면 상담이 필요합니다.", "en": "Alcohol habits may increase liver-related risk and should be discussed."},
                "severity": "caution",
                "tags": ["condition", "liver"],
            },
        ],
        "side_effects": {
            "common": [
                ({"ko": "두통", "en": "Headache"}, {"ko": "지속되면 상담", "en": "Discuss if persistent"}),
                ({"ko": "복부 불편감", "en": "Abdominal discomfort"}, {"ko": "반복되거나 심해지면 약사에게 확인", "en": "Ask a pharmacist if repeated or worsening"}),
                ({"ko": "메스꺼움/변비", "en": "Nausea / constipation"}, {"ko": "반복되면 약사에게 확인", "en": "Ask a pharmacist if repeated"}),
            ],
            "caution": [
                ({"ko": "간 관련 이상 신호", "en": "Possible liver-related warning signs"}, {"ko": "피로, 진한 소변, 황달 등", "en": "Fatigue, dark urine, jaundice, and similar signs"}),
            ],
            "urgent": [
                ({"ko": "심한 근육 통증/힘 빠짐", "en": "Severe muscle pain / weakness"}, {"ko": "발열 또는 어두운 소변과 함께 나타나면 즉시 도움", "en": "Seek help promptly if it occurs with fever or dark urine"}),
            ],
        },
        "evidence": [
            {
                "id": "simvastatin-grapefruit",
                "title": {"ko": "자몽 상호작용", "en": "Grapefruit interaction"},
                "quote": {"ko": "FDA는 일부 경구 약물에서 자몽 관련 경고가 필요하다고 설명합니다.", "en": "FDA notes that some oral medicines need grapefruit-related warnings."},
                "source": "FDA Consumer Update + Drug Interactions label section",
                "url": SOURCE_LINKS["grapefruit"],
            },
            {
                "id": "simvastatin-muscle",
                "title": {"ko": "근육 관련 위험 신호", "en": "Muscle-related red flags"},
                "quote": {"ko": "근병증, 횡문근융해증 경고는 스타틴 계열의 핵심 안전 정보입니다.", "en": "Warnings about myopathy and rhabdomyolysis are core statin safety information."},
                "source": "DailyMed/openFDA adverse reactions and warnings",
                "url": SOURCE_LINKS["openfda"],
            },
            {
                "id": "simvastatin-interactions",
                "title": {"ko": "약물 상호작용", "en": "Drug interactions"},
                "quote": {"ko": "일부 병용 약물은 농도 상승과 부작용 증가에 관여할 수 있습니다.", "en": "Some concomitant medicines may increase exposure and side effects."},
                "source": "Drug Interactions label section",
                "url": SOURCE_LINKS["openfda"],
            },
        ],
    },
    {
        "id": "warfarin",
        "name": "Warfarin",
        "aliases": ["coumadin", "jantoven", "warfarin", "와파린", "쿠마딘"],
        "active": "warfarin sodium",
        "concept": {"ko": "RxCUI 후보: 11289", "en": "RxCUI candidate: 11289"},
        "product": "Tablet, oral",
        "status": {"ko": "샘플 레이블", "en": "Sample label"},
        "label_date": {"ko": "DailyMed/openFDA 레이블 기반", "en": "Based on DailyMed/openFDA labels"},
        "summary": {
            "ko": "혈액 응고를 늦추는 항응고제입니다. 비타민 K 섭취 변화, 음주, 병용 약물, 출혈 신호가 핵심입니다.",
            "en": "An anticoagulant that slows blood clotting. Key checks include vitamin K diet changes, alcohol, other medicines, and bleeding signs.",
        },
        "prechecks": [
            {
                "title": {"ko": "비타민 K 많은 음식은 갑자기 바꾸지 않기", "en": "Do not suddenly change vitamin K-rich foods"},
                "body": {"ko": "케일, 시금치 같은 음식은 완전 금지보다 섭취 패턴을 일정하게 유지하는 것이 중요합니다.", "en": "For foods like kale and spinach, a consistent pattern matters more than complete avoidance."},
                "severity": "caution",
                "context": [],
                "source": "warfarin-vitamin-k",
            },
            {
                "title": {"ko": "술은 출혈 위험을 높일 수 있음", "en": "Alcohol may increase bleeding risk"},
                "body": {"ko": "음주량 변화는 INR과 출혈 위험에 영향을 줄 수 있어 의료진과 상의하세요.", "en": "Changes in alcohol intake may affect INR and bleeding risk, so discuss them with a clinician."},
                "severity": "avoid",
                "context": ["alcohol"],
                "source": "warfarin-alcohol",
            },
            {
                "title": {"ko": "멈추지 않는 출혈은 즉시 도움", "en": "Get immediate help for bleeding that does not stop"},
                "body": {"ko": "검은변, 피 섞인 소변, 심한 두통, 토혈, 멍 증가가 있으면 빠르게 도움을 받으세요.", "en": "Seek help quickly for black stools, blood in urine, severe headache, vomiting blood, or increasing bruising."},
                "severity": "urgent",
                "context": [],
                "source": "warfarin-bleeding",
                "image": "bleeding.svg",
            },
        ],
        "avoid": [
            {
                "title": {"ko": "비타민 K 섭취 급변", "en": "Sudden vitamin K intake change"},
                "body": {"ko": "녹색 잎채소를 갑자기 많이 늘리거나 줄이지 않는 방식으로 관리합니다.", "en": "Avoid sudden large increases or decreases in leafy green intake."},
                "severity": "caution",
                "tags": ["food", "vitamin K"],
            },
            {
                "title": {"ko": "이부프로펜/아스피린 등 임의 병용", "en": "Unreviewed ibuprofen/aspirin use"},
                "body": {"ko": "출혈 위험이 커질 수 있어 처방자 또는 약사 확인이 필요합니다.", "en": "Bleeding risk can increase, so prescriber or pharmacist review is needed."},
                "severity": "avoid",
                "tags": ["drug", "NSAID"],
                "image": "med_interaction.svg",
            },
        ],
        "side_effects": {
            "common": [
                ({"ko": "쉽게 멍이 듦", "en": "Easy bruising"}, {"ko": "갑자기 심해지면 확인", "en": "Check if suddenly worsening"}),
                ({"ko": "가벼운 코피/잇몸 출혈", "en": "Mild nosebleeds / gum bleeding"}, {"ko": "반복되거나 오래가면 상담", "en": "Discuss if repeated or prolonged"}),
            ],
            "caution": [
                ({"ko": "INR 변동", "en": "INR fluctuation"}, {"ko": "음식, 술, 다른 약 변화와 함께 확인", "en": "Review along with food, alcohol, and medication changes"}),
            ],
            "urgent": [
                ({"ko": "멈추지 않는 출혈", "en": "Bleeding that does not stop"}, {"ko": "검은변, 토혈, 피 섞인 소변 포함", "en": "Includes black stools, vomiting blood, or blood in urine"}),
            ],
        },
        "evidence": [
            {
                "id": "warfarin-vitamin-k",
                "title": {"ko": "비타민 K와 식단 일관성", "en": "Vitamin K and diet consistency"},
                "quote": {"ko": "와파린 관리는 비타민 K 섭취량 변화와 INR 변동을 함께 봅니다.", "en": "Warfarin management considers vitamin K intake changes along with INR variation."},
                "source": "Warfarin label dietary guidance",
                "url": SOURCE_LINKS["dailymed"],
            },
            {
                "id": "warfarin-alcohol",
                "title": {"ko": "음주와 출혈 위험", "en": "Alcohol and bleeding risk"},
                "quote": {"ko": "알코올 섭취 변화는 항응고 효과와 출혈 위험에 영향을 줄 수 있습니다.", "en": "Changes in alcohol intake may affect anticoagulation and bleeding risk."},
                "source": "Warnings and precautions",
                "url": SOURCE_LINKS["openfda"],
            },
            {
                "id": "warfarin-bleeding",
                "title": {"ko": "출혈 위험 신호", "en": "Bleeding red flags"},
                "quote": {"ko": "출혈은 항응고제 레이블의 가장 우선순위 높은 안전 정보입니다.", "en": "Bleeding is among the highest-priority safety information in anticoagulant labels."},
                "source": "Boxed warning and adverse reactions",
                "url": SOURCE_LINKS["dailymed"],
            },
        ],
    },
    {
        "id": "fexofenadine",
        "name": "Fexofenadine",
        "aliases": ["allegra", "fexofenadine", "펙소페나딘", "알레그라"],
        "active": "fexofenadine hydrochloride",
        "concept": {"ko": "RxCUI 후보: 87636", "en": "RxCUI candidate: 87636"},
        "product": "Tablet or suspension, oral",
        "status": {"ko": "샘플 레이블", "en": "Sample label"},
        "label_date": {"ko": "FDA 소비자 안내/openFDA 레이블 기반", "en": "Based on FDA consumer guidance/openFDA labels"},
        "summary": {
            "ko": "알레르기 증상 완화에 쓰이는 항히스타민제입니다. 일부 과일주스와 제산제는 약효를 낮출 수 있습니다.",
            "en": "An antihistamine used for allergy relief. Some fruit juices and antacids can reduce effect.",
        },
        "prechecks": [
            {
                "title": {"ko": "자몽, 오렌지, 사과 주스와 함께 먹지 않기", "en": "Do not take with grapefruit, orange, or apple juice"},
                "body": {"ko": "일부 과일주스는 흡수를 낮춰 약이 덜 작동하게 만들 수 있습니다.", "en": "Some fruit juices can reduce absorption and make the medicine work less well."},
                "severity": "avoid",
                "context": [],
                "source": "fexofenadine-juice",
            },
            {
                "title": {"ko": "알루미늄/마그네슘 제산제와 간격 두기", "en": "Separate from aluminum/magnesium antacids"},
                "body": {"ko": "제산제는 흡수를 줄일 수 있어 복용 간격을 확인하세요.", "en": "Antacids can reduce absorption, so check dosing separation."},
                "severity": "caution",
                "context": ["supplements"],
                "source": "fexofenadine-antacid",
            },
        ],
        "avoid": [
            {
                "title": {"ko": "자몽/오렌지/사과 주스", "en": "Grapefruit / orange / apple juice"},
                "body": {"ko": "복용 전후 주스 섭취는 흡수 감소 가능성을 기준으로 표시합니다.", "en": "Juice around dosing is flagged because of possible reduced absorption."},
                "severity": "avoid",
                "tags": ["food", "transporters"],
            },
            {
                "title": {"ko": "알루미늄/마그네슘 제산제", "en": "Aluminum/magnesium antacids"},
                "body": {"ko": "동시 복용 대신 시간 간격을 둬야 할 수 있습니다.", "en": "You may need spacing instead of taking them together."},
                "severity": "caution",
                "tags": ["supplement", "antacid"],
            },
        ],
        "side_effects": {
            "common": [
                ({"ko": "두통", "en": "Headache"}, {"ko": "지속되면 상담", "en": "Discuss if persistent"}),
                ({"ko": "어지러움", "en": "Dizziness"}, {"ko": "운전 전 개인 반응 확인", "en": "Check your response before driving"}),
            ],
            "caution": [
                ({"ko": "약효 감소", "en": "Reduced effect"}, {"ko": "과일주스 또는 제산제와 함께 복용했는지 확인", "en": "Check whether it was taken with fruit juice or antacids"}),
            ],
            "urgent": [
                ({"ko": "심한 알레르기 반응", "en": "Severe allergic reaction"}, {"ko": "호흡곤란, 얼굴/입술 부종은 즉시 도움", "en": "Trouble breathing or face/lip swelling needs immediate help"}),
            ],
        },
        "evidence": [
            {
                "id": "fexofenadine-juice",
                "title": {"ko": "과일주스와 흡수 감소", "en": "Fruit juice and reduced absorption"},
                "quote": {"ko": "FDA는 fexofenadine이 자몽, 오렌지, 사과 주스와 함께 복용 시 효과가 낮아질 수 있다고 설명합니다.", "en": "FDA explains that fexofenadine may be less effective when taken with grapefruit, orange, or apple juice."},
                "source": "FDA Consumer Update",
                "url": SOURCE_LINKS["grapefruit"],
            },
            {
                "id": "fexofenadine-antacid",
                "title": {"ko": "제산제 간격", "en": "Antacid spacing"},
                "quote": {"ko": "알루미늄/마그네슘 제산제는 fexofenadine 흡수에 영향을 줄 수 있습니다.", "en": "Aluminum/magnesium antacids can affect fexofenadine absorption."},
                "source": "Drug interactions label section",
                "url": SOURCE_LINKS["openfda"],
            },
        ],
    },
    {
        "id": "ibuprofen",
        "name": "Ibuprofen",
        "aliases": ["advil", "motrin", "ibuprofen", "이부프로펜"],
        "active": "ibuprofen",
        "concept": {"ko": "RxCUI 후보: 5640", "en": "RxCUI candidate: 5640"},
        "product": "Tablet/capsule/suspension, oral",
        "status": {"ko": "샘플 레이블", "en": "Sample label"},
        "label_date": {"ko": "FDA/openFDA 레이블 기반", "en": "Based on FDA/openFDA labels"},
        "summary": {
            "ko": "통증, 염증, 발열에 쓰이는 NSAID입니다. 음주, 위장 출혈, NSAID 중복, 임신 20주 이후 사용 확인이 중요합니다.",
            "en": "An NSAID used for pain, inflammation, and fever. Key checks include alcohol, stomach bleeding, duplicate NSAIDs, and use after 20 weeks of pregnancy.",
        },
        "prechecks": [
            {
                "title": {"ko": "술과 함께 복용하지 않기", "en": "Do not take with alcohol"},
                "body": {"ko": "알코올은 위장 출혈 위험을 높일 수 있어 복용 기간 중 피하는 쪽이 안전합니다.", "en": "Alcohol can increase stomach bleeding risk, so avoiding it during use is safer."},
                "severity": "avoid",
                "context": ["alcohol"],
                "source": "ibuprofen-alcohol",
            },
            {
                "title": {"ko": "임신 20주 이후는 처방자 확인", "en": "After 20 weeks of pregnancy, check with the prescriber"},
                "body": {"ko": "FDA는 임신 20주 이후 NSAID 사용을 의료진 지시 없이 피하도록 권고합니다.", "en": "FDA recommends avoiding NSAID use after 20 weeks of pregnancy unless directed by a clinician."},
                "severity": "avoid",
                "context": ["pregnancy"],
                "source": "ibuprofen-pregnancy",
            },
            {
                "title": {"ko": "검은변, 토혈, 심한 복통은 즉시 도움", "en": "Black stools, vomiting blood, or severe abdominal pain need immediate help"},
                "body": {"ko": "위장 출혈 신호일 수 있어 빠르게 의료진의 도움을 받으세요.", "en": "These may signal stomach bleeding and require prompt medical help."},
                "severity": "urgent",
                "context": [],
                "source": "ibuprofen-bleeding",
            },
        ],
        "avoid": [
            {
                "title": {"ko": "알코올", "en": "Alcohol"},
                "body": {"ko": "위장 출혈 위험 증가 가능성을 기준으로 피해야 할 조건에 표시합니다.", "en": "Flagged because it may increase stomach bleeding risk."},
                "severity": "avoid",
                "tags": ["condition", "GI bleeding"],
            },
            {
                "title": {"ko": "NSAID 중복 복용", "en": "Duplicate NSAID use"},
                "body": {"ko": "약 이름이 달라도 같은 계열이면 위험이 누적될 수 있습니다.", "en": "Even with different names, risk can add up if the medicines are in the same class."},
                "severity": "avoid",
                "tags": ["drug", "duplicate therapy"],
            },
        ],
        "side_effects": {
            "common": [
                ({"ko": "속쓰림", "en": "Heartburn"}, {"ko": "식사와 함께 복용 가능 여부 확인", "en": "Check whether taking with food is appropriate"}),
                ({"ko": "위 불편감", "en": "Stomach discomfort"}, {"ko": "반복되면 위장 관련 부작용 여부 확인", "en": "Review if stomach discomfort repeats"}),
                ({"ko": "어지러움", "en": "Dizziness"}, {"ko": "운전 전 개인 반응 확인", "en": "Check your response before driving"}),
            ],
            "caution": [
                ({"ko": "혈압 상승 또는 부종", "en": "Blood pressure increase or swelling"}, {"ko": "기저질환이 있으면 확인", "en": "Review if underlying conditions are present"}),
            ],
            "urgent": [
                ({"ko": "검은변/토혈/심한 복통", "en": "Black stools / vomiting blood / severe abdominal pain"}, {"ko": "위장 출혈 가능성", "en": "Possible stomach bleeding"}),
            ],
        },
        "evidence": [
            {
                "id": "ibuprofen-alcohol",
                "title": {"ko": "알코올과 위장 출혈", "en": "Alcohol and stomach bleeding"},
                "quote": {"ko": "NSAID 레이블은 알코올, 위장 출혈, 궤양 위험을 주요 경고로 다룹니다.", "en": "NSAID labels treat alcohol, stomach bleeding, and ulcer risk as major warnings."},
                "source": "NSAID warnings",
                "url": SOURCE_LINKS["openfda"],
            },
            {
                "id": "ibuprofen-pregnancy",
                "title": {"ko": "임신 20주 이후 NSAID", "en": "NSAIDs after 20 weeks of pregnancy"},
                "quote": {"ko": "FDA는 임신 20주 이후 NSAID 사용을 의료진 지시 없이 피하도록 권고합니다.", "en": "FDA recommends avoiding NSAID use after 20 weeks of pregnancy unless directed by a clinician."},
                "source": "FDA Drug Safety Communication",
                "url": SOURCE_LINKS["nsaid_pregnancy"],
            },
            {
                "id": "ibuprofen-bleeding",
                "title": {"ko": "위장 출혈 위험 신호", "en": "Stomach bleeding red flags"},
                "quote": {"ko": "검은변, 토혈, 심한 복통은 즉시 확인해야 하는 신호입니다.", "en": "Black stools, vomiting blood, and severe abdominal pain need immediate review."},
                "source": "Warnings and adverse reactions",
                "url": SOURCE_LINKS["openfda"],
            },
        ],
    },
]


def css() -> None:
    st.html(
        """
        <style>
          :root {
            --ink: #172126;
            --muted: #61707c;
            --line: #dce4e9;
            --green: #12745f;
            --green-soft: #dff4ed;
            --blue: #2c67b0;
            --blue-soft: #e3eef9;
            --amber: #b96712;
            --amber-soft: #faebd8;
            --red: #c84c3e;
            --red-soft: #f9e1dd;
          }
          .stApp {
            background:
              linear-gradient(180deg, rgba(255,255,255,.74), rgba(245,248,247,.96)),
              linear-gradient(135deg, rgba(237,246,243,.74), rgba(244,248,250,.72));
            color: var(--ink);
          }
          section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(255,255,255,.98), rgba(247,251,249,.94));
            border-right: 1px solid var(--line);
          }
          div[data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--line);
            box-shadow: 0 10px 26px rgba(22,38,46,.05);
          }
          div[data-testid="stImage"] img {
            border-radius: 8px;
            border: 2px solid #c9c1b8;
            background: #fffdf9;
            padding: 8px;
            max-height: 174px;
            object-fit: contain;
            box-shadow: 0 12px 24px rgba(92,76,60,.08);
          }
          div[data-testid="stMetricValue"] {
            font-size: 18px;
          }
        </style>
        """
    )


def t(lang: str, key: str) -> str:
    return UI[lang][key]


def l(value: Any, lang: str) -> str:
    if isinstance(value, dict):
        return str(value.get(lang) or value.get("en") or value.get("ko") or "")
    return str(value)


def normalize(value: str) -> str:
    return " ".join(value.lower().strip().split())


def match_drugs(query: str) -> list[dict[str, Any]]:
    q = normalize(query)
    if not q:
        return SAMPLE_DRUGS
    matches = []
    for drug in SAMPLE_DRUGS:
        haystack = " ".join([drug["name"], drug["active"], *drug["aliases"]]).lower()
        if q in haystack:
            matches.append(drug)
    return matches


def evidence_by_id(drug: dict[str, Any], evidence_id: str | None) -> dict[str, Any]:
    for item in drug.get("evidence", []):
        if item["id"] == evidence_id:
            return item
    return drug.get("evidence", [{}])[0]


def ranked_prechecks(drug: dict[str, Any], contexts: set[str]) -> list[dict[str, Any]]:
    cards = list(drug.get("prechecks", []))
    if "pregnancy" in contexts and not any("pregnancy" in item.get("context", []) for item in cards):
        cards.append(
            {
                "title": {"ko": "임신/수유 상황은 약사 또는 처방자 확인", "en": "Pregnancy / breastfeeding: check with pharmacist or prescriber"},
                "body": {
                    "ko": "공식 레이블에 명확한 음식 제한이 없어도 개인별 판단이 필요합니다.",
                    "en": "Even if the official label has no clear food restriction, individual review is needed.",
                },
                "severity": "caution",
                "context": ["pregnancy"],
                "source": drug.get("evidence", [{}])[0].get("id"),
            }
        )
    return sorted(
        cards,
        key=lambda item: SEVERITY[item["severity"]]["score"] * 10
        + (6 if set(item.get("context", [])) & contexts else 0),
        reverse=True,
    )


def risk_label(lang: str, cards: list[dict[str, Any]]) -> tuple[str, str]:
    top_score = max([SEVERITY[item["severity"]]["score"] for item in cards] or [1])
    if top_score >= 4:
        return "urgent", t(lang, "risk_urgent")
    if top_score >= 3:
        return "avoid", t(lang, "risk_high")
    if top_score >= 2:
        return "caution", t(lang, "risk_mid")
    return "info", t(lang, "risk_low")


def severity_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = {key: 0 for key in ["urgent", "avoid", "caution", "info"]}
    for item in items:
        severity = item.get("severity", "info")
        counts[severity if severity in counts else "info"] += 1
    return counts


def context_match_count(items: list[dict[str, Any]], contexts: set[str]) -> int:
    if not contexts:
        return 0
    return sum(1 for item in items if set(item.get("context", [])) & contexts)


def item_search_text(item: dict[str, Any]) -> str:
    return normalize(
        " ".join(
            [
                l(item.get("title", ""), "ko"),
                l(item.get("title", ""), "en"),
                l(item.get("body", ""), "ko"),
                l(item.get("body", ""), "en"),
                " ".join(item.get("tags", [])),
                " ".join(item.get("context", [])),
                str(item.get("image", "")),
            ]
        )
    )


def parse_personal_items(value: str) -> list[dict[str, Any]]:
    chunks = [chunk.strip() for chunk in value.replace("\n", ",").replace(";", ",").split(",")]
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk in chunks:
        normalized = normalize(chunk)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        expanded = set(PERSONAL_TOKEN_ALIASES.get(normalized, (normalized,)))
        expanded.add(QUERY_ALIASES.get(normalized, normalized))
        items.append({"raw": chunk, "tokens": {normalize(token) for token in expanded if token}})
    return items


def free_text_chunks(*values: str) -> list[str]:
    chunks: list[str] = []
    seen: set[str] = set()
    for value in values:
        for chunk in value.replace("\n", ",").replace(";", ",").replace("/", ",").split(","):
            cleaned = chunk.strip()
            key = normalize(cleaned)
            if cleaned and key not in seen:
                chunks.append(cleaned)
                seen.add(key)
    return chunks


def recognized_intake_items(drug: dict[str, Any], personal_text: str, rx_text: str, lang: str) -> list[dict[str, Any]]:
    chunks = [drug.get("name", ""), drug.get("active", ""), *free_text_chunks(personal_text, rx_text)]
    recognized: list[dict[str, Any]] = []
    seen: set[str] = set()

    for chunk in chunks:
        haystack = normalize(chunk)
        if not haystack:
            continue
        for group in INTAKE_TOKEN_GROUPS:
            aliases = tuple(normalize(alias) for alias in group["aliases"])
            if not any(alias and alias in haystack for alias in aliases):
                continue
            if group["canonical"] in seen:
                continue
            recognized.append(
                {
                    "canonical": group["canonical"],
                    "label": l(group["label"], lang),
                    "raw": chunk,
                    "classes": set(group["classes"]),
                    "image": group["image"],
                }
            )
            seen.add(group["canonical"])

    if not recognized:
        fallback_label = drug.get("name", "")
        if fallback_label:
            recognized.append(
                {
                    "canonical": normalize(fallback_label),
                    "label": fallback_label,
                    "raw": fallback_label,
                    "classes": set(),
                    "image": "prescription.svg",
                }
            )
    return recognized


def has_intake(items: list[dict[str, Any]], canonical: str) -> bool:
    return any(item["canonical"] == canonical for item in items)


def has_class(items: list[dict[str, Any]], class_name: str) -> bool:
    return any(class_name in item.get("classes", set()) for item in items)


def item_labels_by_class(items: list[dict[str, Any]], class_name: str) -> list[str]:
    return [item["label"] for item in items if class_name in item.get("classes", set())]


def add_screening_finding(
    findings: list[dict[str, Any]],
    title: dict[str, str],
    body: dict[str, str],
    status: str,
    image: str,
    basis: str,
) -> None:
    findings.append(
        {
            "title": title,
            "body": body,
            "status": status,
            "image": image,
            "basis": basis,
        }
    )


def prescription_screening_findings(
    drug: dict[str, Any],
    cards: list[dict[str, Any]],
    contexts: set[str],
    personal_text: str,
    rx_text: str,
    age_group: str,
    duration_days: int,
    lang: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    intake_items = recognized_intake_items(drug, personal_text, rx_text, lang)
    findings: list[dict[str, Any]] = []
    nsaid_labels = item_labels_by_class(intake_items, "nsaid")

    if has_intake(intake_items, "warfarin") and (has_class(intake_items, "nsaid") or has_intake(intake_items, "alcohol")):
        add_screening_finding(
            findings,
            {"ko": "항응고제와 출혈 위험 조합", "en": "Anticoagulant bleeding-risk combination"},
            {
                "ko": "와파린과 NSAID/아스피린/음주는 출혈 위험을 키울 수 있어 복용 전 확인이 필요합니다.",
                "en": "Warfarin with NSAIDs, aspirin, or alcohol may increase bleeding risk and needs review before use.",
            },
            "avoid",
            "bleeding.svg",
            "Drug interaction / bleeding warning",
        )

    if len(nsaid_labels) >= 2:
        add_screening_finding(
            findings,
            {"ko": "NSAID 계열 중복 가능성", "en": "Possible duplicate NSAID therapy"},
            {
                "ko": f"{', '.join(nsaid_labels)} 조합은 같은 계열 위험이 누적될 수 있습니다.",
                "en": f"{', '.join(nsaid_labels)} may stack class-related risk.",
            },
            "avoid",
            "med_interaction.svg",
            "Therapeutic duplication screen",
        )

    if has_intake(intake_items, "simvastatin") and (has_class(intake_items, "cyp3a4_inhibitor") or has_intake(intake_items, "grapefruit")):
        add_screening_finding(
            findings,
            {"ko": "심바스타틴 농도 상승 가능성", "en": "Possible simvastatin exposure increase"},
            {
                "ko": "자몽 또는 일부 항생제/항진균제는 심바스타틴 관련 근육 부작용 위험을 높일 수 있습니다.",
                "en": "Grapefruit or some antibiotics/antifungals can raise simvastatin-related muscle-risk concerns.",
            },
            "avoid",
            "muscle.svg",
            "Drug interaction / grapefruit warning",
        )

    if has_intake(intake_items, "fexofenadine") and (
        has_intake(intake_items, "fruit_juice") or has_class(intake_items, "antacid") or has_class(intake_items, "mineral")
    ):
        add_screening_finding(
            findings,
            {"ko": "펙소페나딘 흡수 저하 가능성", "en": "Possible reduced fexofenadine absorption"},
            {
                "ko": "과일주스나 제산제/미네랄은 약효를 낮출 수 있어 복용 간격 확인이 필요합니다.",
                "en": "Fruit juice or antacids/minerals can reduce effect, so spacing should be checked.",
            },
            "caution",
            "fruit_juice.svg",
            "Food / absorption interaction screen",
        )

    if has_class(intake_items, "nsaid") and "pregnancy" in contexts:
        add_screening_finding(
            findings,
            {"ko": "임신 중 NSAID 사용 확인", "en": "NSAID use in pregnancy needs review"},
            {
                "ko": "임신 상황에서는 NSAID 복용 전 처방자 또는 약사 확인이 필요합니다.",
                "en": "With pregnancy context, NSAID use should be reviewed with a prescriber or pharmacist.",
            },
            "avoid",
            "pregnancy.svg",
            "Pregnancy / breastfeeding DUR screen",
        )

    if has_intake(intake_items, "pseudoephedrine") and (age_group == "elderly" or has_class(intake_items, "caffeine")):
        add_screening_finding(
            findings,
            {"ko": "혈압/자극 증상 확인", "en": "Blood-pressure or stimulant-effect check"},
            {
                "ko": "슈도에페드린은 혈압, 심박, 불면 관련 반응을 확인해야 합니다.",
                "en": "Pseudoephedrine warrants checking blood pressure, heart-rate, and insomnia-related effects.",
            },
            "caution",
            "blood_pressure.svg",
            "Age / condition review",
        )

    if age_group != "adult":
        add_screening_finding(
            findings,
            {"ko": "연령대별 용량/금기 재확인", "en": "Age-specific dose and contraindication review"},
            {
                "ko": "소아 또는 고령자는 성인 기본 설명만으로 판단하기 어렵기 때문에 원문 용량과 금기를 다시 확인하세요.",
                "en": "Children or older adults need dose and contraindication review beyond the adult default.",
            },
            "review",
            "age.svg",
            "Age DUR screen",
        )

    if duration_days >= 10 and (has_class(intake_items, "nsaid") or has_class(intake_items, "decongestant")):
        add_screening_finding(
            findings,
            {"ko": "장기 복용 전 기간 확인", "en": "Duration check before extended use"},
            {
                "ko": "일부 일반의약품은 며칠 이상 지속 복용 시 원문 stop-use 문구와 처방자 확인이 필요합니다.",
                "en": "Some OTC medicines require stop-use wording and clinician review before extended use.",
            },
            "review",
            "duration.svg",
            "Duration DUR screen",
        )

    if not findings and cards:
        top_card = cards[0]
        add_screening_finding(
            findings,
            top_card.get("title", {"ko": "레이블 기반 확인", "en": "Label-based check"}),
            top_card.get("body", {"ko": t(lang, "screening_clear"), "en": t(lang, "screening_clear")}),
            "caution" if top_card.get("severity") in {"urgent", "avoid"} else "review",
            visual_image_name(top_card),
            "Current medication label",
        )

    return findings, intake_items


def unique_warning_items(drug: dict[str, Any], cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in [*cards, *drug.get("avoid", [])]:
        key = normalize(l(item.get("title", ""), "en") or l(item.get("title", ""), "ko"))
        if key and key not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def personal_matches(drug: dict[str, Any], cards: list[dict[str, Any]], personal_text: str) -> list[dict[str, Any]]:
    parsed = parse_personal_items(personal_text)
    if not parsed:
        return []

    matches: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for entered in parsed:
        for item in unique_warning_items(drug, cards):
            search_text = item_search_text(item)
            if not any(token and token in search_text for token in entered["tokens"]):
                continue
            title_key = normalize(l(item.get("title", ""), "en") or l(item.get("title", ""), "ko"))
            key = (entered["raw"].lower(), title_key)
            if key in seen:
                continue
            matches.append({"input": entered["raw"], "item": item})
            seen.add(key)
    return matches[:6]


def visual_image_path(item: dict[str, Any]) -> Path:
    explicit_image = item.get("image")
    if explicit_image:
        explicit_path = ASSET_DIR / str(explicit_image)
        if explicit_path.exists():
            return explicit_path

    search_text = item_search_text(item)
    for keywords, filename in VISUAL_IMAGE_RULES:
        if any(keyword in search_text for keyword in keywords):
            return ASSET_DIR / filename
    return ASSET_DIR / "review.svg"


def visual_image_name(item: dict[str, Any]) -> str:
    return visual_image_path(item).name


def side_effect_entry(entry: Any) -> tuple[Any, Any, str | None, list[str]]:
    if isinstance(entry, dict):
        return entry.get("title", ""), entry.get("body", ""), entry.get("image"), entry.get("tags", [])
    if isinstance(entry, tuple) and len(entry) >= 3:
        return entry[0], entry[1], entry[2], []
    title_image = visual_image_name({"title": entry[0], "body": ""})
    return entry[0], entry[1], None if title_image == "review.svg" else title_image, []


def avoid_image_path(item: dict[str, Any]) -> Path:
    return visual_image_path(item)


def card(
    title: str,
    body: str,
    severity: str,
    lang: str,
    source: str | None = None,
    tags: list[str] | None = None,
    image: str | None = None,
) -> None:
    sev = SEVERITY[severity]
    badge_color = SEVERITY_COLORS.get(severity, "gray")
    image_path = visual_image_path({"title": title, "body": body, "severity": severity, "tags": tags or [], "image": image})

    with st.container(border=True):
        image_col, text_col = st.columns([0.16, 0.84], gap="medium", vertical_alignment="top")
        with image_col:
            if image_path.exists():
                render_legacy_icon(image_path)
            else:
                st.badge(l(sev, lang), icon=SEVERITY_ICONS.get(severity), color=badge_color)
        with text_col:
            st.badge(l(sev, lang), icon=SEVERITY_ICONS.get(severity), color=badge_color)
            st.markdown(f"**{title}**")
            st.write(body)
            if source:
                st.caption(f"{t(lang, 'source')}: {source}")
            if tags:
                st.caption(" · ".join(tags))


def avoid_card(item: dict[str, Any], lang: str) -> None:
    severity = item.get("severity", "info")
    sev = SEVERITY[severity]
    tags = item.get("tags", [])
    image_path = avoid_image_path(item)

    with st.container(border=True):
        if image_path.exists():
            render_legacy_icon(image_path)
        st.badge(l(sev, lang), icon=SEVERITY_ICONS.get(severity), color=SEVERITY_COLORS.get(severity, "gray"))
        st.markdown(f"**{l(item['title'], lang)}**")
        st.caption(l(item["body"], lang))
        if tags:
            st.caption(" · ".join(tags))


def render_image_check_map(drug: dict[str, Any], cards: list[dict[str, Any]], lang: str) -> None:
    visual_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in [*cards, *drug.get("avoid", [])]:
        title = l(item.get("title", ""), lang)
        key = normalize(title)
        if key and key not in seen:
            visual_items.append(item)
            seen.add(key)
        if len(visual_items) >= 6:
            break

    if not visual_items:
        return

    with st.container(border=True):
        st.badge(t(lang, "image_map"), icon=":material/image:", color="primary")
        st.caption(t(lang, "image_map_copy"))
        for start in range(0, len(visual_items), 3):
            cols = st.columns(3, gap="medium")
            for col, item in zip(cols, visual_items[start : start + 3]):
                severity = item.get("severity", "info")
                with col.container(border=True):
                    image_path = visual_image_path(item)
                    if image_path.exists():
                        render_legacy_icon(image_path)
                    st.badge(
                        l(SEVERITY[severity], lang),
                        icon=SEVERITY_ICONS.get(severity),
                        color=SEVERITY_COLORS.get(severity, "gray"),
                    )
                    st.markdown(f"**{l(item.get('title', ''), lang)}**")
                    if item.get("body"):
                        st.caption(l(item["body"], lang))


def first_side_effect_item(drug: dict[str, Any], key: str) -> dict[str, Any] | None:
    entries = drug.get("side_effects", {}).get(key, [])
    if not entries:
        return None
    title, body, image_name, tags = side_effect_entry(entries[0])
    return {"title": title, "body": body, "image": image_name, "tags": tags}


def all_side_effect_items(drug: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for key, severity in [("urgent", "urgent"), ("caution", "caution"), ("common", "info")]:
        for entry in drug.get("side_effects", {}).get(key, []):
            title, body, image_name, tags = side_effect_entry(entry)
            items.append(
                {
                    "title": title,
                    "body": body,
                    "severity": severity,
                    "image": image_name,
                    "tags": tags,
                }
            )
    return items


def render_side_effect_gallery(drug: dict[str, Any], lang: str) -> None:
    items = all_side_effect_items(drug)
    if not items:
        return

    with st.container(border=True):
        st.badge(t(lang, "side_effect_gallery"), icon=":material/visibility:", color="primary")
        st.caption(t(lang, "side_effect_gallery_copy"))
        for start in range(0, min(len(items), 6), 3):
            cols = st.columns(3, gap="medium")
            for col, item in zip(cols, items[start : start + 3]):
                severity = item.get("severity", "info")
                with col.container(border=True):
                    image_path = visual_image_path(item)
                    if image_path.exists():
                        render_legacy_icon(image_path)
                    st.badge(
                        l(SEVERITY[severity], lang),
                        icon=SEVERITY_ICONS.get(severity),
                        color=SEVERITY_COLORS.get(severity, "gray"),
                    )
                    st.markdown(f"**{l(item.get('title', ''), lang)}**")
                    if item.get("body"):
                        st.caption(l(item["body"], lang))


def action_board_items(drug: dict[str, Any], cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    warnings = unique_warning_items(drug, cards)
    avoid_item = next((item for item in warnings if item.get("severity") == "avoid"), warnings[0] if warnings else None)
    watch_item = next((item for item in warnings if item.get("severity") == "urgent"), None) or first_side_effect_item(drug, "urgent")
    ask_item = next(
        (
            item
            for item in warnings
            if item.get("severity") == "caution" and set(item.get("context", [])) & {"other_meds", "pregnancy", "supplements"}
        ),
        None,
    ) or next((item for item in warnings if item.get("severity") == "caution"), None)

    fallback = warnings[0] if warnings else first_side_effect_item(drug, "common")
    action_items = [
        {"label_key": "action_avoid", "severity": "avoid", "item": avoid_item or fallback},
        {"label_key": "action_watch", "severity": "urgent", "item": watch_item or fallback},
        {"label_key": "action_ask", "severity": "caution", "item": ask_item or fallback},
    ]
    return [item for item in action_items if item["item"]]


def render_action_board(drug: dict[str, Any], cards: list[dict[str, Any]], lang: str) -> None:
    actions = action_board_items(drug, cards)
    if not actions:
        return

    with st.container(border=True):
        st.badge(t(lang, "action_board"), icon=":material/task_alt:", color="primary")
        st.caption(t(lang, "action_board_copy"))
        cols = st.columns(3, gap="medium")
        for col, action in zip(cols, actions):
            item = action["item"]
            severity = item.get("severity", action["severity"])
            with col.container(border=True):
                image_path = visual_image_path(item)
                if image_path.exists():
                    render_legacy_icon(image_path)
                st.badge(
                    t(lang, action["label_key"]),
                    icon=SEVERITY_ICONS.get(severity),
                    color=SEVERITY_COLORS.get(severity, "gray"),
                )
                st.markdown(f"**{l(item.get('title', ''), lang)}**")
                if item.get("body"):
                    st.caption(l(item["body"], lang))


def render_personal_match_panel(drug: dict[str, Any], cards: list[dict[str, Any]], personal_text: str, lang: str) -> None:
    if not parse_personal_items(personal_text):
        return

    matches = personal_matches(drug, cards, personal_text)
    with st.container(border=True):
        st.badge(t(lang, "personal_matches"), icon=":material/manage_search:", color="primary")
        if not matches:
            st.caption(t(lang, "personal_no_matches"))
            return

        for start in range(0, len(matches), 3):
            cols = st.columns(3, gap="medium")
            for col, match in zip(cols, matches[start : start + 3]):
                item = match["item"]
                severity = item.get("severity", "info")
                with col.container(border=True):
                    image_path = visual_image_path(item)
                    if image_path.exists():
                        render_legacy_icon(image_path)
                    st.badge(
                        l(SEVERITY[severity], lang),
                        icon=SEVERITY_ICONS.get(severity),
                        color=SEVERITY_COLORS.get(severity, "gray"),
                    )
                    st.markdown(f"**{l(item.get('title', ''), lang)}**")
                    st.caption(f"{t(lang, 'matched_input')}: {match['input']}")


def dur_status_meta(status: str, lang: str) -> tuple[str, str, str]:
    metadata = {
        "pass": ("dur_pass", "green", ":material/check_circle:"),
        "review": ("dur_review_needed", "blue", ":material/manage_search:"),
        "caution": ("dur_caution", "orange", ":material/report:"),
        "avoid": ("dur_avoid", "red", ":material/block:"),
    }
    label_key, color, icon = metadata.get(status, metadata["review"])
    return t(lang, label_key), color, icon


def dur_review_items(
    drug: dict[str, Any],
    cards: list[dict[str, Any]],
    contexts: set[str],
    personal_text: str,
    age_group: str,
    duration_days: int,
    lang: str,
) -> list[dict[str, Any]]:
    matches = personal_matches(drug, cards, personal_text)
    duplicate_hits = [
        match
        for match in matches
        if any(token in item_search_text(match["item"]) for token in ["duplicate", "nsaid", "중복", "ibuprofen", "aspirin"])
    ]
    interaction_hits = [
        match
        for match in matches
        if any(token in item_search_text(match["item"]) for token in ["interaction", "interacting", "antibiotic", "antifungal", "상호작용", "병용"])
    ]
    food_items = list(drug.get("avoid", []))
    pregnancy_hits = [item for item in cards if "pregnancy" in item.get("context", [])]

    def match_body(hits: list[dict[str, Any]], fallback_key: str) -> str:
        if hits:
            inputs = ", ".join(sorted({hit["input"] for hit in hits}))
            return f"{t(lang, 'matched_input')}: {inputs}"
        return t(lang, fallback_key)

    return [
        {
            "title": t(lang, "dur_dose"),
            "body": t(lang, "dose_review_body"),
            "status": "review",
            "image": "dose.svg",
        },
        {
            "title": t(lang, "dur_duplicate"),
            "body": match_body(duplicate_hits, "duplicate_clear_body"),
            "status": "avoid" if duplicate_hits else "pass",
            "image": "med_interaction.svg",
        },
        {
            "title": t(lang, "dur_interaction"),
            "body": match_body(interaction_hits, "interaction_clear_body"),
            "status": "caution" if interaction_hits else "pass",
            "image": "med_interaction.svg",
        },
        {
            "title": t(lang, "dur_age"),
            "body": t(lang, "age_adult_body") if age_group == "adult" else t(lang, "age_review_body"),
            "status": "pass" if age_group == "adult" else "review",
            "image": "age.svg",
        },
        {
            "title": t(lang, "dur_pregnancy"),
            "body": t(lang, "pregnancy_review_body") if "pregnancy" in contexts or pregnancy_hits else t(lang, "pregnancy_clear_body"),
            "status": "caution" if "pregnancy" in contexts or pregnancy_hits else "pass",
            "image": "pregnancy.svg",
        },
        {
            "title": t(lang, "dur_food"),
            "body": f"{len(food_items)} {t(lang, 'items')} · {t(lang, 'food_body')}" if food_items else t(lang, "personal_no_matches"),
            "status": "avoid" if any(item.get("severity") == "avoid" for item in food_items) else ("caution" if food_items else "pass"),
            "image": visual_image_name(food_items[0]) if food_items else "review.svg",
        },
        {
            "title": t(lang, "dur_duration"),
            "body": t(lang, "duration_review_body") if duration_days else t(lang, "duration_empty_body"),
            "status": "review" if duration_days else "pass",
            "image": "duration.svg",
        },
    ]


def render_dur_review_panel(
    drug: dict[str, Any],
    cards: list[dict[str, Any]],
    contexts: set[str],
    personal_text: str,
    age_group: str,
    duration_days: int,
    lang: str,
) -> None:
    items = dur_review_items(drug, cards, contexts, personal_text, age_group, duration_days, lang)
    with st.container(border=True):
        st.badge(t(lang, "dur_review"), icon=":material/rule:", color="primary")
        st.caption(t(lang, "dur_review_copy"))
        for start in range(0, len(items), 4):
            cols = st.columns(4, gap="medium")
            for col, item in zip(cols, items[start : start + 4]):
                label, color, icon = dur_status_meta(item["status"], lang)
                with col.container(border=True):
                    image_path = visual_image_path({"image": item["image"]})
                    if image_path.exists():
                        render_legacy_icon(image_path)
                    st.badge(label, icon=icon, color=color)
                    st.markdown(f"**{item['title']}**")
                    st.caption(item["body"])


def render_prescription_lens_panel(
    drug: dict[str, Any],
    cards: list[dict[str, Any]],
    contexts: set[str],
    personal_text: str,
    rx_text: str,
    age_group: str,
    duration_days: int,
    lang: str,
) -> None:
    findings, intake_items = prescription_screening_findings(
        drug,
        cards,
        contexts,
        personal_text,
        rx_text,
        age_group,
        duration_days,
        lang,
    )
    avoid_count = sum(1 for item in findings if item["status"] == "avoid")
    review_count = len(findings)
    headline_status = "avoid" if avoid_count else ("caution" if review_count else "pass")
    status_label, status_color, status_icon = dur_status_meta(headline_status, lang)

    with st.container(border=True):
        head_col, status_col = st.columns([0.7, 0.3], vertical_alignment="center")
        with head_col:
            st.badge(t(lang, "smartdur_lens"), icon=":material/rule:", color="primary")
            st.caption(t(lang, "smartdur_lens_copy"))
            st.caption(t(lang, "smartdur_reference"))
        with status_col:
            st.badge(status_label, icon=status_icon, color=status_color)

        metric_cols = st.columns(3)
        metrics = [
            (t(lang, "rx_input_count"), len(intake_items), ":material/prescriptions:", "blue"),
            (t(lang, "rx_signal_count"), review_count, ":material/monitor_heart:", "orange" if review_count else "green"),
            (t(lang, "rx_avoid_count"), avoid_count, ":material/block:", "red" if avoid_count else "green"),
        ]
        for col, (label, value, icon, color) in zip(metric_cols, metrics):
            with col.container(border=True):
                st.badge(label, icon=icon, color=color)
                st.markdown(f"### {value}")

        st.markdown(f"**{t(lang, 'clinical_path')}**")
        st.caption(t(lang, "clinical_path_copy"))
        path_items = [
            (t(lang, "step_label_source"), "prescription.svg", ":material/edit_document:"),
            (t(lang, "step_label_screening"), "review.svg", ":material/rule:"),
            (t(lang, "step_label_action"), "dose.svg", ":material/task_alt:"),
            (t(lang, "step_label_evidence"), "source", ":material/source:"),
        ]
        path_cols = st.columns(4, gap="medium")
        for col, (label, image_name, icon) in zip(path_cols, path_items):
            with col.container(border=True):
                if image_name != "source":
                    image_path = visual_image_path({"image": image_name})
                    if image_path.exists():
                        render_legacy_icon(image_path)
                st.badge(label, icon=icon, color="blue")

        if intake_items:
            st.markdown(f"**{t(lang, 'rx_recognized')}**")
            for start in range(0, min(len(intake_items), 8), 4):
                cols = st.columns(4, gap="medium")
                for col, item in zip(cols, intake_items[start : start + 4]):
                    with col.container(border=True):
                        image_path = visual_image_path({"image": item["image"]})
                        if image_path.exists():
                            render_legacy_icon(image_path)
                        st.markdown(f"**{item['label']}**")
                        if item.get("classes"):
                            st.caption(" · ".join(sorted(item["classes"])[:3]))
        else:
            st.caption(t(lang, "rx_no_input"))

        st.markdown(f"**{t(lang, 'screening_findings')}**")
        for start in range(0, len(findings), 3):
            cols = st.columns(3, gap="medium")
            for col, item in zip(cols, findings[start : start + 3]):
                label, color, icon = dur_status_meta(item["status"], lang)
                with col.container(border=True):
                    image_path = visual_image_path({"image": item["image"]})
                    if image_path.exists():
                        render_legacy_icon(image_path)
                    st.badge(label, icon=icon, color=color)
                    st.markdown(f"**{l(item['title'], lang)}**")
                    st.caption(l(item["body"], lang))
                    st.caption(f"{t(lang, 'finding_basis')}: {item['basis']}")

        st.caption(t(lang, "rx_not_medical_scan"))


def render_visual_overview(
    drug: dict[str, Any],
    cards: list[dict[str, Any]],
    risk_class: str,
    risk_text: str,
    contexts: set[str],
    lang: str,
) -> None:
    avoid_items = list(drug.get("avoid", []))
    evidence_items = list(drug.get("evidence", []))
    counts = severity_counts(cards + avoid_items)
    risk_ratio = SEVERITY[risk_class]["score"] / 4
    context_hits = context_match_count(cards, contexts)
    source_ratio = min(len(evidence_items) / max(len(cards), 1), 1.0)

    with st.container(border=True):
        head_col, badge_col = st.columns([0.72, 0.28], vertical_alignment="center")
        with head_col:
            st.badge(t(lang, "overview_title"), icon=":material/dashboard:", color="primary")
            st.caption(t(lang, "overview_copy"))
        with badge_col:
            st.badge(risk_text, icon=SEVERITY_ICONS.get(risk_class), color=SEVERITY_COLORS.get(risk_class, "gray"))

        meter_col, stats_col = st.columns([0.48, 0.52], gap="large", vertical_alignment="top")
        with meter_col:
            st.markdown(f"**{t(lang, 'risk_meter')}**")
            st.progress(risk_ratio, text=risk_text)
            st.caption(f"{t(lang, 'source_coverage')}: {len(evidence_items)} / {max(len(cards), 1)}")
            st.progress(source_ratio)

        with stats_col:
            metric_cols = st.columns(4)
            metric_data = [
                (t(lang, "precheck_count"), len(cards), ":material/fact_check:", "blue"),
                (t(lang, "avoid_count"), len(avoid_items), ":material/no_food:", "red"),
                (t(lang, "evidence_count"), len(evidence_items), ":material/source:", "green"),
                (t(lang, "context_match"), context_hits, ":material/person_check:", "orange" if context_hits else "gray"),
            ]
            for col, (label, value, icon, color) in zip(metric_cols, metric_data):
                with col.container(border=True):
                    st.badge(label, icon=icon, color=color)
                    st.markdown(f"### {value}")

        st.markdown(f"**{t(lang, 'severity_distribution')}**")
        dist_cols = st.columns(4)
        max_count = max(counts.values()) or 1
        for col, severity in zip(dist_cols, ["urgent", "avoid", "caution", "info"]):
            with col.container(border=True):
                st.badge(
                    l(SEVERITY[severity], lang),
                    icon=SEVERITY_ICONS[severity],
                    color=SEVERITY_COLORS.get(severity, "gray"),
                )
                st.progress(counts[severity] / max_count, text=f"{counts[severity]} {t(lang, 'items')}")

        if contexts:
            selected_labels = [l(context["label"], lang) for context in CONTEXTS if context["id"] in contexts]
            st.caption(f"{t(lang, 'context_selected')}: " + " · ".join(selected_labels))
        else:
            st.caption(t(lang, "context_none"))


def render_brand() -> str:
    from medilens_masthead import emblem_uri, masthead_html

    def keep_localized_choices() -> None:
        # Streamlit needs the selected values again when the option labels change.
        for key in st.session_state:
            if key in {
                "medilens_workspace", "composition_country", "composition_organization_role", "composition_name_type",
                "safety_age", "ml_search_mode", "ml_scan_method", "ml_mobile_view", "ml_mobile_mode",
                "ml_mobile_query", "ml_mobile_kind", "ml_mobile_source", "ml_mobile_scan_method", "ml_mobile_code",
                "ml_mobile_market", "ml_us_kind", "ml_us_scan_method", "ml_us_code",
                "medilens_background_motion", "ml_mobile_motion_enabled",
            } or key.startswith(("amount_basis_", "composition_product_", "ml_scan_pick_", "ml_mfds_public:",
                                 "ml_pharmacy_feature_", "ml_pharmacy_food_", "ml_compare_product_", "ml_question_selection_", "ml_us_product_choice_", "ml_us_label_choice_")):
                st.session_state[key] = st.session_state[key]

    with st.container(
        key="medilens-masthead",
        horizontal=True,
        horizontal_alignment="distribute",
        vertical_alignment="center",
    ):
        brand_slot = st.empty()
        lang = st.segmented_control(
            "Language / 언어",
            options=["en", "ko"],
            default="en",
            required=True,
            key="medilens_language",
            on_change=keep_localized_choices,
            format_func=lambda value: "English" if value == "en" else "한국어",
            label_visibility="collapsed",
        )
        brand_slot.html(masthead_html(lang))
    with st.sidebar.container(border=True):
        st.markdown("## ToxiGuard")
        st.caption(t(lang, "top_copy"))
        st.badge("FDA label", icon=":material/verified:", color="green")
        st.badge("RxNorm concept", icon=":material/hub:", color="blue")
        st.badge("SPL source", icon=":material/source:", color="gray")
    motion = st.sidebar.toggle(
        "화면 움직임" if lang == "ko" else "Illustration motion",
        value=True,
        key="medilens_background_motion",
        help="로고·성분·배경의 움직임을 함께 켜거나 끕니다. 기기의 동작 줄이기 설정을 따릅니다." if lang == "ko" else "Pause or resume the logo, ingredient illustrations and the background. Respects your device’s reduced-motion setting.",
    )
    artwork = b64encode((ASSET_DIR / "medilens-digital-background.png").read_bytes()).decode("ascii")
    style = Path(__file__).with_name("medilens_brand.css").read_text()
    style += Path(__file__).with_name("medilens_masthead.css").read_text()
    motion_state = "running" if motion else "paused"
    st.html(
        f'<style>.stApp{{--medilens-artwork:url("data:image/png;base64,{artwork}");'
        f'--medilens-emblem-url:url("{emblem_uri()}");'
        f'--medilens-motion:{motion_state};}}{style}</style>'
    )
    return lang


def render_drug_header(drug: dict[str, Any], lang: str) -> None:
    with st.container(border=True):
        status_col, date_col = st.columns([0.32, 0.68], vertical_alignment="center")
        status_col.badge(l(drug.get("status"), lang), icon=":material/verified_user:", color="green")
        date_col.caption(l(drug.get("label_date"), lang))
        st.markdown(f"# {drug['name']}")
        st.write(l(drug["summary"], lang))

    c1, c2, c3 = st.columns(3)
    metrics = [
        (c1, t(lang, "active_ingredient"), drug["active"]),
        (c2, t(lang, "concept"), l(drug["concept"], lang)),
        (c3, t(lang, "product"), drug["product"]),
    ]
    for col, label, value in metrics:
        with col.container(border=True):
            st.caption(label)
            st.markdown(f"**{value}**")


def render_evidence_flow(drug: dict[str, Any], cards: list[dict[str, Any]], lang: str) -> None:
    first = cards[0] if cards else {}
    evidence = evidence_by_id(drug, first.get("source"))
    with st.container(border=True):
        st.markdown(f"### {t(lang, 'evidence_flow')}")
        for label, value in [
            (t(lang, "advice"), l(first.get("title", ""), lang)),
            (t(lang, "evidence"), l(evidence.get("quote", ""), lang)),
            (t(lang, "source"), evidence.get("source", "openFDA / DailyMed / RxNorm")),
        ]:
            with st.container(border=True):
                st.markdown(f"**{label}**")
                st.caption(value)


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def fetch_openfda(query: str) -> dict[str, Any] | None:
    cleaned = query.strip().replace('"', "")
    if not cleaned:
        return None

    for field in OPENFDA_SEARCH_FIELDS:
        search = f'{field}:"{cleaned}"'
        url = f"https://api.fda.gov/drug/label.json?search={urllib.parse.quote(search)}&limit=1"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "ToxiGuard-MediLens/0.1"})
            with urllib.request.urlopen(request, timeout=10, context=HTTPS_CONTEXT) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        results = payload.get("results") or []
        if results:
            return build_external_drug(results[0], query, source_url=url)
    return None


def first(value: Any) -> str:
    if isinstance(value, list) and value:
        return str(value[0])
    return str(value or "")


def text_from_fields(label: dict[str, Any], fields: list[str]) -> str:
    chunks = []
    for field in fields:
        value = label.get(field)
        if isinstance(value, list):
            chunks.extend(str(item) for item in value if item)
        elif value:
            chunks.append(str(value))
    return " ".join(" ".join(chunk.split()) for chunk in chunks)


def sentences(value: str, limit: int = 3) -> list[str]:
    clean = " ".join(value.split())
    if not clean:
        return []
    pieces = []
    for chunk in clean.replace("? ", ". ").replace("! ", ". ").split(". "):
        item = chunk.strip(" .")
        if 28 <= len(item) <= 220:
            pieces.append(item + ".")
        if len(pieces) >= limit:
            break
    return pieces


from label_sources import daily_med_url


def rxnorm_url(openfda: dict[str, Any]) -> str:
    rxcui = first(openfda.get("rxcui"))
    if rxcui:
        return f"https://mor.nlm.nih.gov/RxNav/search?searchBy=RXCUI&searchTerm={urllib.parse.quote(rxcui)}"
    return SOURCE_LINKS["rxnorm"]


def build_external_drug(label: dict[str, Any], query: str, source_url: str) -> dict[str, Any]:
    openfda = label.get("openfda", {})
    name = first(openfda.get("brand_name")) or first(openfda.get("generic_name")) or query
    active = first(openfda.get("substance_name")) or first(openfda.get("generic_name")) or first(label.get("active_ingredient")) or "Needs review"
    product = ", ".join(part for part in [first(openfda.get("dosage_form")), first(openfda.get("route"))] if part) or "Needs review"
    indication_text = text_from_fields(label, ["indications_and_usage", "purpose"])
    warning_text_source = text_from_fields(
        label,
        [
            "warnings",
            "warnings_and_cautions",
            "drug_interactions",
            "adverse_reactions",
            "contraindications",
            "stop_use",
            "do_not_use",
            "when_using",
            "ask_doctor_or_pharmacist",
        ],
    )
    adverse_text_source = text_from_fields(label, ["adverse_reactions"])
    urgent_text_source = text_from_fields(label, ["stop_use", "do_not_use", "contraindications"])
    warning_text = warning_text_source.lower()
    official_summary = " ".join(sentences(indication_text, 2))
    if not official_summary:
        official_summary = " ".join(sentences(warning_text_source, 1))
    dailymed = daily_med_url(label, openfda)
    rxnav = rxnorm_url(openfda)

    evidence = [
        {
            "id": "external-label",
            "title": {"ko": "openFDA 레이블 원문", "en": "Original openFDA label"},
            "quote": {
                "ko": f"검색어 '{query}'로 openFDA Drug Label API에서 FDA 제출 레이블을 가져왔습니다.",
                "en": f"The FDA-submitted label was retrieved from openFDA Drug Label API for '{query}'.",
            },
            "source": "openFDA Drug Label API",
            "url": source_url,
        },
        {
            "id": "external-dailymed",
            "title": {"ko": "DailyMed SPL 레이블", "en": "DailyMed SPL label"},
            "quote": {
                "ko": "openFDA 레코드의 SPL set_id를 기반으로 DailyMed 원문 레이블 링크를 연결했습니다.",
                "en": "The DailyMed source-label link is derived from the SPL set_id in the openFDA record.",
            },
            "source": "DailyMed Structured Product Labeling",
            "url": dailymed,
        },
        {
            "id": "external-rxnorm",
            "title": {"ko": "RxNorm 표준 개념", "en": "RxNorm standard concept"},
            "quote": {
                "ko": "가능한 경우 openFDA 레코드의 RxCUI를 이용해 표준 약물 개념으로 연결합니다.",
                "en": "When available, the RxCUI in the openFDA record links this result to a standard medication concept.",
            },
            "source": "RxNorm / RxNav",
            "url": rxnav,
        },
    ]
    prechecks: list[dict[str, Any]] = []
    avoid: list[dict[str, Any]] = []

    def add(item_id: str, ko_title: str, en_title: str, ko_body: str, en_body: str, severity: str, contexts: list[str], tags: list[str]) -> None:
        evidence_id = f"external-{item_id}"
        image_name = visual_image_name(
            {
                "title": {"ko": ko_title, "en": en_title},
                "body": {"ko": ko_body, "en": en_body},
                "tags": tags,
                "context": contexts,
            }
        )
        evidence.append(
            {
                "id": evidence_id,
                "title": {"ko": ko_title, "en": en_title},
                "quote": {"ko": ko_body, "en": en_body},
                "source": "openFDA label section",
                "url": source_url,
            }
        )
        item = {
            "title": {"ko": ko_title, "en": en_title},
            "body": {"ko": ko_body, "en": en_body},
            "severity": severity,
            "context": contexts,
            "source": evidence_id,
            "image": image_name,
        }
        prechecks.append(item)
        if severity in {"avoid", "caution"}:
            avoid.append({**item, "tags": tags})

    if "grapefruit" in warning_text:
        add("grapefruit", "자몽 상호작용 주의", "Grapefruit interaction warning", "레이블에서 자몽 관련 문구가 확인되었습니다. 복용 전 원문과 약사 상담을 확인하세요.", "The label includes grapefruit-related wording. Review the source label and check with a pharmacist before use.", "avoid", [], ["food", "grapefruit"])
    if "alcohol" in warning_text:
        add("alcohol", "음주 관련 주의", "Alcohol caution in label", "레이블에서 알코올 관련 주의 문구가 확인되었습니다.", "The label includes alcohol-related caution wording.", "caution", ["alcohol"], ["condition", "alcohol"])
    if any(word in warning_text for word in ["drowsiness", "dizzy", "driving", "machinery"]):
        add("driving", "운전/기계 조작 전 개인 반응 확인", "Check your response before driving or operating machinery", "졸림, 어지러움, 운전 관련 문구가 확인되었습니다.", "The label includes wording about drowsiness, dizziness, or driving.", "caution", ["driving"], ["condition", "driving"])
    if any(word in warning_text for word in ["sunlight", "photosensitivity", "tanning"]):
        add("sun", "햇빛 노출 주의", "Sun exposure caution", "광과민성 또는 햇빛 노출 관련 문구가 확인되었습니다.", "The label includes wording about photosensitivity or sun exposure.", "caution", ["sun"], ["environment", "sun"])
    if any(word in warning_text for word in ["tyramine", "cheese"]):
        add("cheese", "치즈/티라민 음식 확인", "Check cheese or tyramine-rich foods", "레이블에서 치즈 또는 티라민 음식 관련 문구가 확인되었습니다.", "The label includes wording about cheese or tyramine-rich foods.", "avoid", [], ["food", "cheese", "tyramine"])
    if any(word in warning_text for word in ["milk", "dairy"]):
        add("milk", "우유/유제품 간격 확인", "Check spacing from milk or dairy", "레이블에서 우유 또는 유제품 관련 문구가 확인되었습니다.", "The label includes wording about milk or dairy products.", "caution", ["supplements"], ["food", "milk", "dairy"])
    if any(word in warning_text for word in ["caffeine", "coffee"]):
        add("coffee", "커피/카페인 섭취 확인", "Check coffee or caffeine intake", "레이블에서 커피 또는 카페인 관련 문구가 확인되었습니다.", "The label includes wording about coffee or caffeine.", "caution", [], ["food", "coffee", "caffeine"])
    if any(word in warning_text for word in ["calcium", "iron", "magnesium", "antacid"]):
        add("minerals", "미네랄/제산제 간격 확인", "Check spacing from minerals or antacids", "미네랄 또는 제산제 관련 문구가 확인되었습니다.", "The label includes wording about minerals or antacids.", "caution", ["supplements"], ["supplement", "antacid", "absorption"])
    if any(word in warning_text for word in ["pregnancy", "pregnant", "breastfeeding", "lactation"]):
        add("pregnancy", "임신/수유 관련 레이블 확인", "Pregnancy / breastfeeding label caution", "임신, 수유 또는 특정 인구집단 관련 문구가 확인되었습니다.", "The label includes wording about pregnancy, breastfeeding, or specific populations.", "caution", ["pregnancy"], ["condition", "pregnancy"])
    if not prechecks:
        add("review", "원문 레이블 확인 필요", "Review source label", "자동 추출된 특정 음식/환경 제한은 없습니다. 원문 레이블의 warnings, interactions 섹션을 확인하세요.", "No specific food or environment restriction was automatically extracted. Review the warnings and interactions sections in the source label.", "info", [], ["review"])

    def section_card(ko_title: str, en_title: str, ko_body: str, en_body: str) -> dict[str, Any]:
        title = {"ko": ko_title, "en": en_title}
        body = {"ko": ko_body, "en": en_body}
        return {
            "title": title,
            "body": body,
            "image": visual_image_name({"title": title, "body": body}),
        }

    def section_cards(text: str, ko_title: str, en_title: str, ko_fallback: str, en_fallback: str, limit: int = 2) -> list[dict[str, Any]]:
        extracted = sentences(text, limit)
        if not extracted:
            return [section_card(ko_title, en_title, ko_fallback, en_fallback)]
        return [
            section_card(ko_title, en_title, f"레이블 원문: {sentence}", sentence)
            for sentence in extracted
        ]

    return {
        "id": f"external-{normalize(name).replace(' ', '-')}",
        "name": name,
        "aliases": [query.lower(), name.lower()],
        "active": active,
        "concept": {"ko": first(openfda.get("rxcui")) or "RxCUI 확인 필요", "en": first(openfda.get("rxcui")) or "RxCUI needs review"},
        "product": product,
        "status": {"ko": "openFDA 조회", "en": "openFDA lookup"},
        "label_date": {"ko": f"effective_time {label.get('effective_time', 'unknown')}", "en": f"effective_time {label.get('effective_time', 'unknown')}"},
        "summary": {
            "ko": f"openFDA 레이블에서 기본 정보를 가져왔습니다. {official_summary or '세부 원문은 근거 링크에서 확인할 수 있습니다.'}",
            "en": official_summary or "Basic information was loaded from the openFDA label. Detailed source text is available through the evidence links.",
        },
        "prechecks": prechecks,
        "avoid": avoid,
        "side_effects": {
            "common": section_cards(
                adverse_text_source,
                "부작용 섹션 요약",
                "Adverse reactions section",
                "adverse reactions 섹션이 구조화되어 있지 않습니다. 원문 레이블을 확인하세요.",
                "The adverse reactions section is not structured in this label. Review the source label.",
            ),
            "caution": section_cards(
                warning_text_source,
                "주의 문구 요약",
                "Warnings section",
                "warnings 또는 precautions 섹션을 원문에서 확인하세요.",
                "Check the warnings or precautions section in the source label.",
            ),
            "urgent": section_cards(
                urgent_text_source,
                "즉시 확인할 문구",
                "Stop-use / contraindication section",
                "호흡곤란, 얼굴 부종, 심한 알레르기 반응은 즉시 도움을 받아야 합니다.",
                "Trouble breathing, face swelling, or severe allergic reaction needs immediate help.",
                limit=1,
            ),
        },
        "evidence": evidence,
    }


def main() -> None:
    css()
    if "external_drug" not in st.session_state:
        st.session_state.external_drug = None
    if "external_query" not in st.session_state:
        st.session_state.external_query = ""
    if "external_miss_query" not in st.session_state:
        st.session_state.external_miss_query = ""

    lang = render_brand()
    workspace_names = {
        "mobile": "약 찾기 · 나의 지갑" if lang == "ko" else "Medicine & my wallet",
        "composition": "성분 분석 · 국가별 검색" if lang == "ko" else "Composition & country search",
        "safety": "기존 안전성 보기" if lang == "ko" else "Safety overview",
    }
    workspace = st.sidebar.radio("보기 / Workspace", list(workspace_names), key="medilens_workspace", format_func=workspace_names.get)
    from medilens_support import render_support_sidebar
    render_support_sidebar(lang)
    if workspace == "mobile":
        from medilens_mobile_ui import render_mobile
        render_mobile(lang)
        return
    if workspace == "composition":
        st.sidebar.caption(f"{APP_NAME} · 국내 아스피린 품목" if lang == "ko" else f"{APP_NAME} · Korean aspirin labels")
        st.sidebar.caption("공식 출처: DailyMed · 의약품안전나라 · PMDA · HPRA" if lang == "ko" else "Official sources: DailyMed · MFDS · PMDA · HPRA")
        from composition_ui import render_composition
        render_composition(lang)
        return

    query = st.sidebar.text_input(t(lang, "search"), value="", help=t(lang, "search_help"), key="safety_query")
    normalized_query = normalize(query)
    matches = match_drugs(query)
    external_matches_query = (
        bool(normalized_query)
        and st.session_state.external_drug
        and st.session_state.external_query == normalized_query
    )

    if external_matches_query:
        selected = st.session_state.external_drug
        st.sidebar.success(t(lang, "external_loaded"))
        st.sidebar.caption(t(lang, "official_result"))
    elif matches:
        selected_name = st.sidebar.selectbox(
            t(lang, "search_results"),
            options=[drug["name"] for drug in matches],
            index=0,
            help=t(lang, "sample_result"),
            key=f"safety_sample_{normalized_query}",
        )
        selected = next(drug for drug in matches if drug["name"] == selected_name)
    elif normalized_query and st.session_state.external_miss_query != normalized_query:
        with st.spinner(t(lang, "official_searching")):
            found = fetch_openfda(official_query(query))
        if found:
            st.session_state.external_drug = found
            st.session_state.external_query = normalized_query
            st.session_state.external_miss_query = ""
            st.rerun()
        st.session_state.external_miss_query = normalized_query
        selected = SAMPLE_DRUGS[0]
        st.sidebar.warning(t(lang, "search_not_found"))
    else:
        selected = SAMPLE_DRUGS[0]
        if normalized_query:
            st.sidebar.warning(t(lang, "search_not_found"))
        else:
            st.sidebar.caption(t(lang, "sample_result"))

    st.sidebar.markdown(f"### {t(lang, 'try_openfda')}")
    st.sidebar.caption(t(lang, "source_lookup_caption"))
    refresh_label = t(lang, "refresh_official") if normalized_query else t(lang, "openfda_button")
    if st.sidebar.button(refresh_label, type="primary", icon=":material/search:", use_container_width=True):
        lookup_source = query.strip() or selected["name"]
        lookup_key = normalize(query) or normalize(selected["name"])
        if not lookup_source:
            st.sidebar.warning(t(lang, "no_query"))
        else:
            with st.spinner(t(lang, "official_searching")):
                found = fetch_openfda(official_query(lookup_source))
            if found:
                st.session_state.external_drug = found
                st.session_state.external_query = lookup_key
                st.session_state.external_miss_query = ""
                st.rerun()
            else:
                st.session_state.external_miss_query = lookup_key
                st.sidebar.error(t(lang, "lookup_empty"))

    st.sidebar.markdown(f"### {t(lang, 'context')}")
    active_contexts: set[str] = set()
    for context in CONTEXTS:
        checked = st.sidebar.checkbox(l(context["label"], lang), help=l(context["note"], lang), key=f"context-{context['id']}")
        if checked:
            active_contexts.add(context["id"])

    age_group = st.sidebar.selectbox(
        t(lang, "age_group"),
        options=["adult", "child", "elderly"],
        index=0,
        format_func=lambda value: t(lang, f"age_{value}"),
        key="safety_age",
    )
    duration_days = int(
        st.sidebar.number_input(
            t(lang, "duration_days"),
            min_value=0,
            max_value=365,
            value=0,
            step=1,
            help=t(lang, "duration_help"),
            key="safety_duration",
        )
    )

    personal_items_text = st.sidebar.text_area(
        t(lang, "personal_items"),
        value="",
        help=t(lang, "personal_items_help"),
        placeholder="aspirin, grapefruit, calcium, coffee",
        height=88,
        key="safety_personal_items",
    )
    rx_items_text = st.sidebar.text_area(
        t(lang, "rx_items"),
        value="",
        help=t(lang, "rx_items_help"),
        placeholder=t(lang, "rx_items_placeholder"),
        height=96,
        key="safety_rx_items",
    )

    st.sidebar.markdown(f"### {t(lang, 'sources')}")
    st.sidebar.link_button("RxNorm", SOURCE_LINKS["rxnorm"], icon=":material/hub:", use_container_width=True)
    st.sidebar.link_button("openFDA Drug Label", SOURCE_LINKS["openfda"], icon=":material/open_in_new:", use_container_width=True)
    st.sidebar.link_button("DailyMed SPL", SOURCE_LINKS["dailymed"], icon=":material/source:", use_container_width=True)
    st.sidebar.caption(t(lang, "source_note"))

    install_legacy_style()
    with st.container(key="legacy-safety"):
        with st.container(border=True):
            st.caption(t(lang, "top_eyebrow"))
            st.markdown(f"## {t(lang, 'top_title')}")
            st.write(t(lang, "top_copy"))

        render_drug_header(selected, lang)

        cards = ranked_prechecks(selected, active_contexts)
        risk_class, risk_text = risk_label(lang, cards)
        render_visual_overview(selected, cards, risk_class, risk_text, active_contexts, lang)
        render_prescription_lens_panel(
            selected,
            cards,
            active_contexts,
            personal_items_text,
            rx_items_text,
            age_group,
            duration_days,
            lang,
        )
        render_dur_review_panel(selected, cards, active_contexts, personal_items_text, age_group, duration_days, lang)
        render_action_board(selected, cards, lang)
        render_personal_match_panel(selected, cards, personal_items_text, lang)
        render_image_check_map(selected, cards, lang)
        render_side_effect_gallery(selected, lang)

        left, right = st.columns([1.08, 0.92], gap="large")
        with left:
            with st.container(border=True):
                title_col, risk_col = st.columns([0.72, 0.28], vertical_alignment="center")
                title_col.markdown(f"### {t(lang, 'precheck')}")
                risk_col.badge(
                    risk_text,
                    icon=SEVERITY_ICONS.get(risk_class),
                    color=SEVERITY_COLORS.get(risk_class, "gray"),
                )
            for item in cards:
                evidence = evidence_by_id(selected, item.get("source"))
                card(l(item["title"], lang), l(item["body"], lang), item["severity"], lang, evidence.get("source"), image=item.get("image"))

        with right:
            render_evidence_flow(selected, cards, lang)

        side_col, avoid_col = st.columns([1, 1], gap="large")
        with side_col:
            st.markdown(f"### {t(lang, 'side_effects')}")
            tab_common = st.expander(t(lang, "common"), expanded=True)
            tab_caution = st.expander(t(lang, "caution_tab"), expanded=True)
            tab_urgent = st.expander(t(lang, "urgent_tab"), expanded=True)
            for tab, key, severity in [
                (tab_common, "common", "info"),
                (tab_caution, "caution", "caution"),
                (tab_urgent, "urgent", "urgent"),
            ]:
                with tab:
                    for entry in selected.get("side_effects", {}).get(key, []):
                        title, body, image_name, tags = side_effect_entry(entry)
                        card(l(title, lang), l(body, lang), severity, lang, tags=tags, image=image_name)

        with avoid_col:
            st.markdown(f"### {t(lang, 'avoid')}")
            for item in selected.get("avoid", []):
                avoid_card(item, lang)

        st.markdown(f"### {t(lang, 'evidence')}")
        for item in selected.get("evidence", []):
            with st.expander(l(item["title"], lang), expanded=False):
                st.markdown(f"**{l(item['title'], lang)}**")
                st.write(l(item["quote"], lang))
                st.caption(f"{t(lang, 'source')}: {item['source']}")
                st.link_button(t(lang, "view_source"), item["url"], icon=":material/open_in_new:")

        st.info(t(lang, "disclaimer"))


if __name__ == "__main__":
    main()
