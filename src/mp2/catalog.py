"""What the generator draws on: sectors, project types and clause pools.

All of it is invented for this exercise. Niche project types are the ones whose terms
sheets carry `is_niche_project = true`.
"""

from __future__ import annotations

SECTORS: tuple[str, ...] = (
    "transportation", "water and wastewater", "stormwater and flood control", "energy",
    "healthcare facilities", "education facilities", "commercial real estate",
    "industrial manufacturing", "ports and waterways", "aviation", "telecommunications",
    "parks and recreation", "municipal buildings", "housing", "environmental remediation",
    "mining", "data centers", "geospatial and surveying",
)

# project type -> (lead discipline, sector hint)
STANDARD_PROJECTS: dict[str, tuple[str, str]] = {
    "bridge rehabilitation": ("structural", "transportation"),
    "roadway widening": ("civil", "transportation"),
    "intersection safety improvements": ("traffic", "transportation"),
    "stormwater master plan": ("water resources", "stormwater and flood control"),
    "water treatment plant expansion": ("environmental", "water and wastewater"),
    "sewer rehabilitation program": ("civil", "water and wastewater"),
    "school building renovation": ("structural", "education facilities"),
    "medical office building": ("mechanical", "healthcare facilities"),
    "warehouse and distribution center": ("structural", "industrial manufacturing"),
    "parking structure": ("structural", "commercial real estate"),
    "site development for retail center": ("civil", "commercial real estate"),
    "park and trail design": ("landscape architecture", "parks and recreation"),
    "fire station": ("architecture", "municipal buildings"),
    "affordable housing complex": ("civil", "housing"),
    "campus utility master plan": ("electrical", "education facilities"),
    "GIS asset inventory and mapping": ("geospatial", "geospatial and surveying"),
    "topographic and boundary survey": ("surveying", "geospatial and surveying"),
    "seawall replacement": ("coastal", "ports and waterways"),
    "solar farm interconnection": ("electrical", "energy"),
    "building condition assessment": ("structural", "municipal buildings"),
}

NICHE_PROJECTS: dict[str, tuple[str, str]] = {
    "nuclear plant seismic requalification": ("structural", "energy"),
    "offshore wind foundation design": ("geotechnical", "energy"),
    "rail signalling and train control upgrade": ("systems", "transportation"),
    "airfield lighting and navaid relocation": ("electrical", "aviation"),
    "tailings dam safety review": ("geotechnical", "mining"),
    "hospital operating-suite HVAC retrofit": ("mechanical", "healthcare facilities"),
    "cleanroom fit-out for semiconductor fab": ("mechanical", "industrial manufacturing"),
    "data center liquid-cooling plant": ("mechanical", "data centers"),
    "contaminated sediment dredging design": ("environmental", "environmental remediation"),
    "digital twin of a water distribution network": ("geospatial", "water and wastewater"),
}

# Clauses almost every owner names first. The first three required clauses of a terms
# sheet (its core) are drawn from here.
CORE_POOL: tuple[str, ...] = (
    "standard_of_care", "limitation_of_liability", "indemnification",
    "professional_liability_insurance", "scope_of_services", "compensation",
    "termination_for_convenience", "ownership_of_documents",
)

# Further clauses a terms sheet may require or prefer.
SUPPORT_POOL: tuple[str, ...] = (
    "payment_terms", "schedule_of_performance", "additional_services", "general_insurance",
    "consequential_damages_waiver", "confidentiality", "data_use", "termination_for_cause",
    "suspension", "dispute_resolution", "governing_law", "force_majeure", "assignment",
    "subconsultants", "construction_phase_services", "hazardous_materials",
    "certifications", "record_retention", "third_party_beneficiaries",
)

# Clauses a terms sheet never asks for but an agreement may add: the extras that lower
# the overlap of an otherwise complete agreement.
EXTRA_POOL: tuple[str, ...] = ("warranty",) + SUPPORT_POOL
