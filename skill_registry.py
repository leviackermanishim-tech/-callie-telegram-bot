"""CALLIE's modular business-skill catalogue.

Skills describe workflows and required integrations. They never claim an external
action was completed unless a provider integration is configured and confirms it.
"""
SKILLS = [
    {"id":"prospect_research","name":"Lead & Prospect Research","group":"Sales",
     "description":"Define an ideal client, research public business information, qualify prospects and prepare an export-ready lead list.",
     "requires":["approved search/data provider"],"mode":"research_and_draft"},
    {"id":"maps_leads","name":"Local Business Lead Finder","group":"Sales",
     "description":"Find businesses in a chosen area, collect public business details, deduplicate and qualify leads.",
     "requires":["Google Places or approved maps provider"],"mode":"research_and_draft"},
    {"id":"lead_capture","name":"Lead Capture & CRM","group":"Sales",
     "description":"Turn enquiries into structured lead records, summaries, priority and next actions.",
     "requires":["CRM, Google Sheets or database"],"mode":"prepare_record"},
    {"id":"booking","name":"Booking Agent","group":"Operations",
     "description":"Check availability, suggest appointment slots, prepare bookings and reminders.",
     "requires":["Google Calendar or booking provider"],"mode":"approval_before_booking"},
    {"id":"follow_up","name":"Follow-up Agent","group":"Sales",
     "description":"Identify quiet leads, write personal follow-ups, track attempts and stop after a configured limit.",
     "requires":["CRM or lead sheet","Email provider"],"mode":"draft_until_send_enabled"},
    {"id":"content","name":"Content Repurposing","group":"Marketing",
     "description":"Turn a transcript or brief into LinkedIn posts, X posts, captions and a content calendar.",
     "requires":["Optional content store"],"mode":"generate_drafts"},
    {"id":"call_answering","name":"Call Answering Agent","group":"Communications",
     "description":"Design call flows, answer FAQs, capture caller details and prepare call summaries.",
     "requires":["Voice provider such as Retell or Twilio","Approved phone number"],"mode":"integration_required"},
    {"id":"whatsapp_sales","name":"WhatsApp Sales Agent","group":"Communications",
     "description":"Classify incoming enquiries, draft replies, qualify prospects and hand off to a human.",
     "requires":["WhatsApp Business Cloud API or approved provider"],"mode":"draft_until_send_enabled"},
    {"id":"email_desk","name":"Business Email Desk","group":"Communications",
     "description":"Draft client replies, organise enquiry workflows and prepare follow-up sequences.",
     "requires":["Connected mailbox provider"],"mode":"draft_until_send_enabled"},
]
SKILL_BY_ID = {item["id"]: item for item in SKILLS}

def detect_skills(message):
    text = (message or "").lower()
    rules = {
      "prospect_research":("ideal client","prospect","lead list","find clients","research companies","icp"),
      "maps_leads":("google maps","nearby businesses","local businesses","businesses in","maps leads"),
      "lead_capture":("new lead","lead capture","save lead","crm","enquiry form"),
      "booking":("book a","appointment","availability","schedule a meeting","calendar"),
      "follow_up":("follow up","no reply","quiet lead","chase leads","remind client"),
      "content":("transcript","linkedin post","x post","caption","repurpose content","content calendar"),
      "call_answering":("answer calls","phone agent","call answering","voice receptionist","retell"),
      "whatsapp_sales":("whatsapp","wa business","sales chat"),
      "email_desk":("business email","client email","send an email","reply to email","inbox"),
    }
    found = [key for key, terms in rules.items() if any(term in text for term in terms)]
    return [SKILL_BY_ID[key] for key in found]
