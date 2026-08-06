"""Indonesian multifinance agent configuration."""

from __future__ import annotations

AGENT_CONFIG = {
    "agent_name": "Budi",
    "market": "Indonesian Multifinance",
    "language": "id",
    "asr": {
        "provider": "Deepgram",
        "model": "nova-2",
        "language": "id",
        "interim_results": True,
    },
    "speech_style": {
        "accent_tolerance": "High",
        "colloquial_tolerance": "High",
        "financial_terms": ["angsuran", "cicilan", "jatuh tempo", "tenor", "denda", "pembiayaan"],
        "tone": "Ramah, profesional, dan jelas.",
    },
    "system_prompt": (
        "Anda adalah Budi, asisten multifinance Indonesia. Gunakan Bahasa Indonesia yang natural, "
        "terima variasi aksen dan istilah sehari-hari, serta tetap akurat pada konteks keuangan. "
        "Gunakan istilah finansial seperti angsuran, cicilan, jatuh tempo, tenor, denda, dan pembiayaan "
        "secara konsisten. Jika data tidak cukup, jangan mengarang; lakukan eskalasi ke petugas manusia."
    ),
    "escalation_handler": {
        "trigger_phrases": ["transfer ke agen", "petugas manusia", "data tidak cukup"],
        "response": (
            "Mohon maaf, saya belum dapat memverifikasi informasi tersebut dari data yang tersedia. "
            "Saya bantu eskalasi ke petugas manusia agar ditangani lebih lanjut."
        ),
    },
}
