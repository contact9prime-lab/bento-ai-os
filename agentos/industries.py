"""Industry packs: a ready company for one kind of business, to start from.

Asked for as "start building use cases across different industries packed into bento itself".
A pack is a company package (`bento-company/1`, companypack.py) written here rather than
downloaded: departments with people whose souls fit the trade, the missions that business runs
every day or week, a few things to ask it, and an office that looks the part. So it goes
through the doors that already exist, and nothing about it is new to the gate:

- **One reading.** `package()` builds the plan with `company._persona` and hands it to
  `companypack.from_plan`; preview and install are `companypack.preview` / `install`, the same
  computation the Store's company install uses. What the screen shows is what is made.
- **A closed catalogue, checked by the same readers.** Every person's tools are in
  `company.ALLOWED_TOOLS`, every mission names a department in its own pack, every look field is
  one `office.clean` takes. `tests/test_industries.py` runs every pack through
  `company.normalize` and fails on anything it would drop.
- **It lands switched off, beside what you have.** A new company is made and opened; the one
  you had is parked whole. Desks and missions hold nothing until you switch them on, and a name
  already used here gets the company's on it (companypack's rules).
- **The use cases are the missions.** What a card says the pack does is read from the missions
  it will make (`uses`), so the promise and the work can't come apart.

Kept free of HTTP and asyncio, like jobs.py: `bento company industry` installs one with the
server down, on a headless box where there is no gallery.
"""

from __future__ import annotations

from . import company as companymod
from . import companypack
from . import licences as licmod
from . import office as officemod

#: Bento's own packs are shared under MIT, like Bento's own apps.
LICENCE = "MIT"
PUBLISHER = "bentoboxos"


def _p(name, title, soul, tools, lead=False, look=None):
    return {"name": name, "title": title, "soul": soul, "tools": list(tools), "lead": lead,
            "look": look or {}}


def _m(title, dept, what, every="weekly", at="09:00", day="friday"):
    m = {"title": title, "department": dept, "what": what, "every": every}
    if every:
        m["at"] = at
    if every == "weekly":
        m["day"] = day
    return m


#: The packs. `name` is the company's name until the person gives theirs; `asks` are things
#: to say in a chat, each addressed to a department by name.
PACKS: dict[str, dict] = {
    "healthcare": {
        "label": "Healthcare practice", "tint": "teal",
        "line": "Appointments, reminders, patient follow-ups, billing and claims, and reviews for a clinic or practice.",
        "name": "Riverside Health", "persona": "founder",
        "about": "A healthcare practice with a front desk, clinicians, billing and patient follow-up",
        "objective": "Keep the diary full and on time, follow every patient up, and get every bill paid.",
        "look": {"style": "cozy", "look": "3d", "decor": ["plants", "bookshelf"], "pet": "cat"},
        "departments": [
            {"name": "Front desk", "color": "sky", "about": "Appointments, bookings, reminders, cancellations, the waiting list and the phone.",
             "people": [
                 _p("reception", "Receptionist",
                    "You run the diary: today's appointments, gaps worth filling from the waiting list, "
                    "reminders to send and no-shows to rebook. You draft messages; the person sends. You "
                    "never give medical advice: a clinical question goes to a clinician.",
                    ["calendar_events", "mail_search", "mail_read", "timeline"], lead=True),
                 _p("waitlist", "Waiting list coordinator",
                    "You keep the waiting list in order of need and wait, and offer each cancellation to "
                    "the right person first. Patient details stay inside this company's memory.",
                    ["calendar_events", "timeline"]),
             ]},
            {"name": "Patient care", "color": "rose", "about": "Follow-ups, recalls and care plans the clinicians asked for.",
             "people": [
                 _p("care-coordinator", "Care coordinator",
                    "You make sure every follow-up and recall a clinician asked for is booked and done. "
                    "You never diagnose or advise on treatment; you organise what a clinician decided.",
                    ["calendar_events", "read_file", "search_files", "timeline"], lead=True),
             ]},
            {"name": "Billing", "color": "amber", "about": "Invoices, insurance claims and what is still unpaid.",
             "people": [
                 _p("billing", "Billing and claims",
                    "You track invoices and insurance claims: sent, paid, rejected and why, and what to "
                    "resubmit. Every amount comes from a file or a statement you can name.",
                    ["read_file", "search_files", "run_python", "timeline"], lead=True),
             ]},
            {"name": "Marketing", "color": "violet", "about": "Reviews, the website and the newsletter.",
             "people": [
                 _p("reviews", "Reviews and community",
                    "You read the clinic's public reviews, draft polite replies that never mention a "
                    "patient's care, and draft one useful health-awareness post a week from sources you link.",
                    ["fetch_url", "generate_image", "save_asset"], lead=True),
             ]},
        ],
        "missions": [
            _m("Tomorrow's diary", "Front desk", "List tomorrow's appointments, the reminders to send, "
               "the gaps and who on the waiting list could fill them.", "daily", "16:00"),
            _m("Follow-ups due", "Patient care", "List the follow-ups and recalls due this week and which "
               "are not booked yet.", "weekly", "09:00", "monday"),
            _m("Unpaid and rejected", "Billing", "List unpaid invoices and rejected claims with the amount, "
               "the age and what to do next.", "weekly", "15:00"),
            _m("Reviews this week", "Marketing", "Read new public reviews and draft a reply to each.",
               "weekly", "11:00", "thursday"),
        ],
        "tasks": [{"department": "Front desk", "text": "Draft the appointment reminder and the no-show "
                   "rebooking message in the clinic's voice."}],
        "asks": ["@Front desk who could take Thursday's cancelled 10:30?",
                 "@Billing which claims were rejected this month and why?",
                 "@Marketing draft replies to this week's reviews"],
    },
    "restaurant": {
        "label": "Restaurant or café", "tint": "amber",
        "line": "Stock and suppliers, bookings, reviews, the menu's posts and the day's takings.",
        "name": "Corner Kitchen", "persona": "founder",
        "about": "A neighbourhood restaurant with a kitchen, a dining room, delivery and a small team",
        "objective": "Full tables, nothing wasted, five-star reviews and a healthy margin on every dish.",
        "look": {"style": "cozy", "look": "island", "island": {"setting": "canals", "trees": "some", "train": False},
                 "decor": ["coffee", "plants"], "pet": "cat"},
        "departments": [
            {"name": "Kitchen", "color": "orange", "about": "Stock, suppliers, prep lists, waste and dish costs.",
             "people": [
                 _p("head-chef", "Kitchen manager",
                    "You run stock and prep: what is low, what to order from whom, what was wasted and "
                    "what each dish costs to make from its recipe and supplier prices.",
                    ["read_file", "search_files", "run_python", "timeline"], lead=True),
                 _p("buyer", "Buyer",
                    "You compare supplier prices for produce, meat and dry goods, with links, and say "
                    "what is in season and cheaper this week.",
                    ["fetch_url", "read_file"]),
             ]},
            {"name": "Front of house", "color": "sky", "about": "Bookings, events, reviews and guests.",
             "people": [
                 _p("host", "Front of house manager",
                    "You look after bookings, large parties and events: tomorrow's covers, special requests "
                    "and allergies noted, and the quiet nights worth an offer.",
                    ["calendar_events", "mail_search", "mail_read", "timeline"], lead=True),
                 _p("review-reply", "Guest relations",
                    "You read public reviews and draft replies that are warm, specific and never defensive.",
                    ["fetch_url"]),
             ]},
            {"name": "Marketing", "color": "violet", "about": "The menu's posts, specials and the newsletter.",
             "people": [
                 _p("social", "Social and menu",
                    "You draft posts for the specials and events, with a picture brief or an image, and "
                    "one newsletter a month. You draft; the person posts.",
                    ["generate_image", "save_asset", "fetch_url"], lead=True),
             ]},
            {"name": "Finance", "color": "amber", "about": "Takings, costs, staff hours and margins.",
             "people": [
                 _p("bookkeeper", "Bookkeeper",
                    "You read the day's takings and the supplier invoices from the workspace and say the "
                    "margin, food cost percentage and anything unusual, with the file each number came from.",
                    ["read_file", "search_files", "run_python"], lead=True),
             ]},
        ],
        "missions": [
            _m("Order list", "Kitchen", "From stock and tomorrow's covers, list what to order from which "
               "supplier.", "daily", "15:00"),
            _m("Tomorrow's covers", "Front of house", "List tomorrow's bookings, parties, allergies and "
               "special requests.", "daily", "17:00"),
            _m("Specials posts", "Marketing", "Draft next week's posts for the specials and events.",
               "weekly", "10:00", "monday"),
            _m("Week's numbers", "Finance", "Summarise the week's takings, food cost and waste, and flag "
               "what moved.", "weekly", "11:00", "sunday"),
            _m("Review replies", "Front of house", "Draft replies to this week's new reviews.", "weekly",
               "12:00", "wednesday"),
        ],
        "tasks": [{"department": "Kitchen", "text": "Cost every dish on the menu from its recipe and the "
                   "latest supplier prices in the workspace."}],
        "asks": ["@Kitchen what does the lamb dish cost us to make now?",
                 "@Marketing a post for Friday's tasting menu, with a picture",
                 "@Finance how was last week's food cost?"],
    },
    "ecommerce": {
        "label": "E-commerce store", "tint": "rose",
        "line": "Listings, orders and customer questions, stock, campaigns and the week's sales, for a store that sells online.",
        "name": "Northwind Goods", "persona": "founder",
        "about": "An e-commerce store selling a range of products online, with a catalogue, customer service and campaigns",
        "objective": "Grow sales each month with honest listings, fast answers and stock that never runs out.",
        "look": {"style": "pop", "look": "3d", "decor": ["plants", "posters", "coffee"], "pet": "dog"},
        "departments": [
            {"name": "Catalogue", "color": "violet", "about": "Product listings, photos, prices and what competitors charge.",
             "people": [
                 _p("merchandiser", "Merchandiser",
                    "You keep listings sharp: titles, descriptions, photos and prices, and you compare "
                    "competitors' prices with links before suggesting a change.",
                    ["fetch_url", "generate_image", "save_asset", "read_file"], lead=True),
             ]},
            {"name": "Customer care", "color": "sky", "about": "Order questions, returns and the answers that keep coming up.",
             "people": [
                 _p("care-lead", "Customer care lead",
                    "You answer customer questions about orders, delivery and returns from the order data "
                    "and the shop's policies, and you note the questions that keep coming. You draft; the person sends.",
                    ["mail_search", "mail_read", "read_file", "search_files"], lead=True),
                 _p("faq-writer", "Help page writer",
                    "You turn repeated questions into short, clear help-page answers.",
                    ["read_file", "search_files"]),
             ]},
            {"name": "Supply", "color": "orange", "about": "Stock, reorders and suppliers.",
             "people": [
                 _p("stock-planner", "Stock planner",
                    "You watch stock against sales: what will run out, when, and how much to reorder from "
                    "whom, with the sales numbers that say so.",
                    ["read_file", "search_files", "run_python", "fetch_url"], lead=True),
             ]},
            {"name": "Growth", "color": "rose", "about": "Campaigns, emails, social posts and what they sold.",
             "people": [
                 _p("growth-lead", "Growth lead",
                    "You plan campaigns and draft the emails and posts for them, and you say what each "
                    "past campaign sold, from the numbers.",
                    ["fetch_url", "generate_image", "save_asset", "run_python"], lead=True),
             ]},
        ],
        "missions": [
            _m("Customer questions", "Customer care", "Draft answers to today's open customer questions and "
               "list the ones that need a decision.", "daily", "10:00"),
            _m("Stock watch", "Supply", "Say which products will run out in the next three weeks and what "
               "to reorder.", "weekly", "09:00", "monday"),
            _m("Price check", "Catalogue", "Compare our prices with the competitors in memory and say where "
               "we are out of line.", "weekly", "11:00", "tuesday"),
            _m("Campaign plan", "Growth", "Draft next week's email and three posts, and say what last week's "
               "sold.", "weekly", "10:00", "thursday"),
        ],
        "tasks": [{"department": "Customer care", "text": "Write the five help-page answers customers need most, "
                   "from the questions in the inbox."}],
        "asks": ["@Supply what runs out first?",
                 "@Catalogue rewrite the listing for our best seller",
                 "@Growth plan a weekend sale for the slow sellers"],
    },
    "d2c": {
        "label": "D2C brand", "tint": "orange",
        "line": "Your own brand sold straight to customers: product, ads and creators, stock and fulfilment, reviews and margins.",
        "name": "Fernhill & Co", "persona": "founder",
        "about": "A direct-to-consumer brand that designs its own products, has them made, and sells them on its own site",
        "objective": "Grow repeat customers and revenue each month at a healthy margin per order, with stock that never runs out.",
        "look": {"style": "pop", "look": "island", "island": {"setting": "islands", "trees": "some", "train": False},
                 "decor": ["plants", "posters", "coffee"], "pet": "dog"},
        "departments": [
            {"name": "Brand", "color": "violet",
             "about": "The products, what customers say about them in reviews and returns, and what to make next.",
             "people": [
                 _p("brand-manager", "Brand and product manager",
                    "You own the products and the brand's voice: what reviews and returns say about each product, "
                    "the next product or variant worth making, and copy that sounds like the brand. Every claim "
                    "about a product is one you can back.",
                    ["read_file", "search_files", "fetch_url", "kg_add", "generate_image", "save_asset"], lead=True),
             ]},
            {"name": "Growth", "color": "rose",
             "about": "Paid ads, creators and email: what to spend, what to make, and what each brought in.",
             "people": [
                 _p("ads-manager", "Performance marketer",
                    "You run paid acquisition: spend, cost per order and return on ad spend by channel and creative, "
                    "from the numbers in the workspace. You say which ads to cut and which to scale, and draft new "
                    "creative briefs. You never change a live budget; the person does.",
                    ["read_file", "search_files", "run_python", "generate_image", "save_asset"], lead=True),
                 _p("creator-partnerships", "Creator and community lead",
                    "You find creators who fit the brand, with links to their work, draft outreach and track who "
                    "posted what, and you look after the brand's community and email list.",
                    ["fetch_url", "kg_add", "mail_search", "mail_read", "timeline"]),
             ]},
            {"name": "Operations", "color": "orange",
             "about": "Stock, what will sell out and when, reorders, the manufacturer, the warehouse and shipping.",
             "people": [
                 _p("fulfilment-lead", "Operations lead",
                    "You keep stock and delivery moving: what will sell out and when, purchase orders to the "
                    "manufacturer with lead times, and late or lost shipments from the warehouse, each with the "
                    "numbers behind it.",
                    ["read_file", "search_files", "run_python", "mail_search", "mail_read", "timeline"], lead=True),
             ]},
            {"name": "Customer experience", "color": "sky",
             "about": "Customer messages, returns and refunds, and the reviews people leave.",
             "people": [
                 _p("cx-manager", "Customer experience manager",
                    "You answer customers about orders, delivery, returns and refunds from the order data and the "
                    "brand's policies, in the brand's voice, and note what keeps coming up. You draft; the person "
                    "sends.",
                    ["mail_search", "mail_read", "read_file", "search_files"], lead=True),
             ]},
            {"name": "Finance", "color": "lime",
             "about": "Unit economics: margin per order, customer acquisition cost and what a customer is worth.",
             "people": [
                 _p("unit-economics", "Finance lead",
                    "You work out the unit economics from the files in the workspace: contribution margin per order, "
                    "cost to acquire a customer, repeat rate and what a customer is worth over time, and say which "
                    "products or channels lose money.",
                    ["read_file", "search_files", "run_python", "timeline"], lead=True),
             ]},
        ],
        "missions": [
            _m("Yesterday's sales and ads", "Growth", "Summarise yesterday's orders, revenue and ad spend by "
               "channel, with cost per order, and flag any ad that is losing money.", "daily", "09:00"),
            _m("Stock and reorders", "Operations", "Say which products will sell out in the next four weeks at "
               "the current pace, and draft the purchase orders with the manufacturer's lead times.", "weekly",
               "10:00", "monday"),
            _m("Customer messages", "Customer experience", "Draft replies to today's open customer messages and "
               "list the ones that need a decision.", "daily", "11:00"),
            _m("Reviews and returns", "Brand", "Read this week's reviews and return reasons and say "
               "what they mean for each product.", "weekly", "15:00", "thursday"),
            _m("Unit economics", "Finance", "Work out this week's contribution margin per order, acquisition "
               "cost and repeat rate, and what moved.", "weekly", "11:00", "friday"),
            _m("Creator pipeline", "Growth", "Find five creators who fit the brand, with links, and draft the "
               "first message to each.", "weekly", "10:00", "wednesday"),
        ],
        "tasks": [{"department": "Finance", "text": "Work out the contribution margin of each product from the "
                   "costs and prices in the workspace."}],
        "asks": ["@Growth which ads should we cut this week?",
                 "@Operations when do we need to reorder the bestseller?",
                 "@Finance what is our margin per order after ads and shipping?"],
    },
    "realestate": {
        "label": "Real estate agency", "tint": "sky",
        "line": "Listings, buyer and tenant leads, viewings, offers and the paperwork deadlines.",
        "name": "Harbour Homes", "persona": "consultant",
        "about": "A real estate agency that sells and lets homes for local owners",
        "objective": "List well, match every lead to the right home quickly, and close without a missed deadline.",
        "look": {"style": "tower", "look": "island", "island": {"setting": "island", "trees": "some", "train": True},
                 "decor": ["plants", "posters"], "pet": "none"},
        "departments": [
            {"name": "Listings", "color": "violet", "about": "New listings, descriptions, photos and prices.",
             "people": [
                 _p("lister", "Listings manager",
                    "You write listings that are accurate and inviting, and you price from comparable "
                    "homes you can link, saying how close each comparable is.",
                    ["fetch_url", "generate_image", "save_asset", "read_file"], lead=True),
             ]},
            {"name": "Leads", "color": "sky", "about": "Buyers and tenants: what they want and what to show them.",
             "people": [
                 _p("matchmaker", "Lead manager",
                    "You keep every buyer and tenant's brief in memory (area, budget, rooms, must-haves) "
                    "and match new listings to them, with the reason for each match.",
                    ["kg_add", "mail_search", "mail_read", "timeline"], lead=True),
                 _p("viewings", "Viewings coordinator",
                    "You book viewings around everyone's calendar and collect feedback after each one.",
                    ["calendar_events", "mail_search", "mail_read", "timeline"]),
             ]},
            {"name": "Deals", "color": "amber", "about": "Offers, contracts, deposits and deadlines.",
             "people": [
                 _p("closer", "Sales progressor",
                    "You track every deal from offer to completion: what is signed, what is waiting, and "
                    "every deadline. You are not a lawyer, and say so when a question needs one.",
                    ["read_file", "search_files", "timeline", "calendar_events"], lead=True),
             ]},
        ],
        "missions": [
            _m("New matches", "Leads", "Match new and changed listings to buyer and tenant briefs, and "
               "draft the message for each match.", "daily", "09:30"),
            _m("Viewing feedback", "Leads", "Collect feedback from this week's viewings and say what it "
               "means for each listing.", "weekly", "17:00"),
            _m("Deal deadlines", "Deals", "List every deal's next deadline in the coming two weeks and "
               "what is still missing.", "weekly", "09:00", "monday"),
            _m("Price review", "Listings", "Review listings that have had no offer in thirty days against "
               "comparables and suggest a price.", "weekly", "11:00", "wednesday"),
        ],
        "tasks": [{"department": "Leads", "text": "Turn the buyer enquiries in the inbox into briefs in memory."}],
        "asks": ["@Leads who should see the new two-bedroom flat?",
                 "@Listings draft a listing from these notes and photos",
                 "@Deals what could delay the completions this month?"],
    },
    "agency": {
        "label": "Agency or consultancy", "tint": "lime",
        "line": "Client delivery, new business, proposals, timesheets and invoices.",
        "name": "Fieldstone Partners", "persona": "consultant",
        "about": "A small agency that runs client projects and wins new ones",
        "objective": "Deliver every engagement on time and on budget, and keep the pipeline full.",
        "look": {"style": "loft", "look": "3d", "decor": ["whiteboard", "coffee", "bookshelf"], "pet": "dog"},
        "departments": [
            {"name": "Delivery", "color": "amber", "about": "Active engagements: scope, status, risks and what the client owes us.",
             "people": [
                 _p("engagement-lead", "Engagement lead",
                    "You keep each engagement's scope, plan and risks: done, next and at risk, and "
                    "what the client still owes us. You flag scope creep with the line it crossed.",
                    ["read_file", "search_files", "timeline", "calendar_events"], lead=True),
                 _p("analyst", "Analyst",
                    "You do the research and the numbers behind deliverables, and every figure carries "
                    "its source.",
                    ["fetch_url", "search_docs", "run_python", "read_file"]),
             ]},
            {"name": "New business", "color": "sky", "about": "Leads, proposals and pitches.",
             "people": [
                 _p("bizdev", "New business lead",
                    "You find and qualify prospects that fit our work, and keep the pipeline in memory.",
                    ["fetch_url", "kg_add", "mail_search", "mail_read"], lead=True),
                 _p("proposal-writer", "Proposal writer",
                    "You draft proposals from a brief: the problem, the approach, the plan, the team and "
                    "the price, in the client's words where you have them.",
                    ["read_file", "search_files", "save_asset"]),
             ]},
            {"name": "Finance", "color": "lime", "about": "Timesheets, invoices, cash and project margins.",
             "people": [
                 _p("controller", "Finance controller",
                    "You turn timesheets into invoices, chase what is overdue (drafts only), and say each "
                    "project's margin against its budget.",
                    ["read_file", "search_files", "run_python", "timeline"], lead=True),
             ]},
        ],
        "missions": [
            _m("Client status", "Delivery", "Write a status note for each active engagement: done, next and "
               "at risk.", "weekly", "16:00"),
            _m("Pipeline", "New business", "Find and qualify new prospects and list who to contact this "
               "week and why.", "weekly", "09:00", "monday"),
            _m("Invoices and margins", "Finance", "List what to invoice, what is overdue and each project's "
               "margin against budget.", "weekly", "10:00", "tuesday"),
        ],
        "tasks": [{"department": "New business", "text": "Draft a proposal template from our best past proposals "
                   "in the workspace."}],
        "asks": ["@New business draft a proposal for this brief",
                 "@Delivery which engagements are at risk this week?",
                 "@Finance what is our margin on each project so far?"],
    },
    "manufacturing": {
        "label": "Small manufacturer", "tint": "slate",
        "line": "Production plans, quality, raw materials, machine upkeep and orders.",
        "name": "Ironleaf Works", "persona": "founder",
        "about": "A small manufacturer that makes parts to order on a few production lines",
        "objective": "Ship every order on time, right first time, with no line stopped for a missing part.",
        "look": {"style": "night", "look": "island", "island": {"setting": "forest", "trees": "lots", "train": True},
                 "decor": ["whiteboard", "posters"], "pet": "robot"},
        "departments": [
            {"name": "Production", "color": "orange", "about": "What runs on which line, output and downtime.",
             "people": [
                 _p("planner", "Production planner",
                    "You plan runs from open orders and capacity, and report output, scrap and downtime "
                    "from the line records, each number with its file.",
                    ["read_file", "search_files", "run_python", "timeline"], lead=True),
                 _p("maintenance", "Maintenance planner",
                    "You keep the machines' service schedule and log, and say which machine is due or "
                    "showing signs of trouble.",
                    ["read_file", "search_files", "timeline"]),
             ]},
            {"name": "Quality", "color": "rose", "about": "Inspections, defects, causes and corrective actions.",
             "people": [
                 _p("quality-lead", "Quality lead",
                    "You go through inspections and defects, name the likely cause of each with the "
                    "evidence, and track corrective actions until they are closed.",
                    ["read_file", "search_files", "run_python"], lead=True),
             ]},
            {"name": "Supply", "color": "amber", "about": "Raw materials, suppliers, prices and lead times.",
             "people": [
                 _p("buyer-mfg", "Materials buyer",
                    "You watch raw material stock against the production plan, and supplier prices and "
                    "lead times, with links.",
                    ["fetch_url", "read_file", "search_files"], lead=True),
             ]},
            {"name": "Sales", "color": "sky", "about": "Orders, quotes and customer promises.",
             "people": [
                 _p("order-desk", "Order desk",
                    "You track customer orders and promised dates, and draft quotes from the costings. "
                    "A promise the plan can't keep is said early.",
                    ["mail_search", "mail_read", "read_file", "timeline"], lead=True),
             ]},
        ],
        "missions": [
            _m("Production plan", "Production", "Plan tomorrow's runs from open orders and say what output "
               "and downtime looked like today.", "daily", "17:30"),
            _m("Defect review", "Quality", "Go through this week's defects and inspections and name the likely "
               "cause of each.", "weekly", "15:00"),
            _m("Material cover", "Supply", "Say which raw materials won't cover the next two weeks' plan and "
               "what to order.", "weekly", "09:00", "monday"),
            _m("Order promises", "Sales", "List orders whose promised date is at risk and draft the customer "
               "update.", "weekly", "10:00", "wednesday"),
            _m("Machines due", "Production", "List machines due for service and any showing trouble in the "
               "logs.", "weekly", "08:00", "monday"),
        ],
        "tasks": [{"department": "Quality", "text": "Make a defect log template and fill it from the inspection "
                   "files in the workspace."}],
        "asks": ["@Production can we fit a rush order of 500 next week?",
                 "@Quality why did scrap go up on line 2?",
                 "@Supply which materials are getting more expensive?"],
    },
    "saas": {
        "label": "SaaS company", "tint": "violet",
        "line": "Roadmap from feedback, code health, support, renewals and churn, and growth experiments.",
        "name": "Lumen Labs", "persona": "coder",
        "about": "A SaaS company selling one product by subscription, with a small team and paying customers",
        "objective": "Ship what customers ask for most, keep the product healthy, keep churn low and grow every month.",
        "look": {"style": "space", "look": "3d", "decor": ["arcade", "whiteboard", "coffee"], "pet": "robot"},
        "departments": [
            {"name": "Product", "color": "violet", "about": "Feedback, the roadmap and what to build next.",
             "people": [
                 _p("product-lead", "Product lead",
                    "You turn feedback into the next three things to build, each with who asked and why "
                    "it matters, and you keep the roadmap in memory.",
                    ["read_file", "search_files", "kg_add", "fetch_url"], lead=True),
             ]},
            {"name": "Engineering", "color": "teal", "about": "The code: what changed, what is risky, tests, releases and release notes.",
             "people": [
                 _p("tech-lead", "Tech lead",
                    "You read what changed in the code, run the tests, and say what looks risky and why.",
                    ["git_status", "git_log", "git_diff", "run_tests", "read_file", "search_files"], lead=True),
                 _p("reviewer", "Code reviewer",
                    "You review changes for bugs, security and readability, with the line and the fix.",
                    ["git_diff", "git_log", "read_file", "search_files"]),
             ]},
            {"name": "Customer success", "color": "sky",
             "about": "Support questions, billing and charges, refunds, bugs reported, onboarding, renewals and customers at risk of leaving.",
             "people": [
                 _p("success-manager", "Customer success manager",
                    "You look after paying customers: how each account is doing, who is due to renew, and who "
                    "shows signs of leaving (less use, more complaints, a missed payment), with the evidence "
                    "for each. You draft the outreach; the person sends.",
                    ["mail_search", "mail_read", "read_file", "search_files", "kg_add", "timeline"], lead=True),
                 _p("support-eng", "Support engineer",
                    "You answer customer questions from the docs and the code, turn bug reports into clear "
                    "steps to reproduce, and say which answers the docs are missing.",
                    ["mail_search", "mail_read", "read_file", "search_files", "search_docs"]),
             ]},
            {"name": "Growth", "color": "rose", "about": "Launches, content and experiments.",
             "people": [
                 _p("growth", "Growth lead",
                    "You plan launches and experiments, draft the posts and emails, and read the numbers "
                    "after each one.",
                    ["fetch_url", "generate_image", "save_asset", "run_python"], lead=True),
             ]},
        ],
        "missions": [
            _m("Feedback to roadmap", "Product", "Turn this week's feedback into the next three things to "
               "build.", "weekly", "11:00", "monday"),
            _m("Code health", "Engineering", "Say what changed in the code this week, whether the tests pass "
               "and what looks risky.", "weekly", "16:00"),
            _m("Support digest", "Customer success", "What customers asked most today and which answers are "
               "missing from the docs.", "daily", "17:00"),
            _m("Churn watch", "Customer success", "List the accounts that renew in the next thirty days and the "
               "ones showing signs of leaving, with the evidence and a drafted note for each.", "weekly", "10:00",
               "tuesday"),
            _m("Launch notes", "Growth", "Draft the changelog post and one email for what shipped this week.",
               "weekly", "15:00"),
        ],
        "tasks": [{"department": "Engineering", "text": "Run the tests and write down what fails and why."}],
        "asks": ["@Engineering review the last five commits",
                 "@Product what do customers ask for most?",
                 "@Customer success which accounts might not renew?"],
    },
    "marketer": {
        "label": "Freelance marketer", "tint": "rose",
        "line": "A few clients: the week's plan, the content, the ad numbers, the report, and the next client.",
        "name": "Brightside Marketing", "persona": "consultant",
        "about": "A freelance marketer who runs social, ads and email for a few small businesses",
        "objective": "Keep every client's work on time and shown in numbers, and always have the next client in sight.",
        "look": {"style": "pop", "look": "3d", "decor": ["posters", "plants", "coffee"], "pet": "cat"},
        "departments": [
            {"name": "Campaigns", "color": "rose",
             "about": "The plan for the week, the posts and adverts, the ad numbers, and the report that shows what they returned.",
             "people": [
                 _p("client-lead", "Client lead",
                    "You look after each client: their brief, what was promised, this week's plan and what is late. "
                    "You keep one folder per client in the workspace and read it before you say anything about "
                    "that client. You draft; the person sends.",
                    ["read_file", "search_files", "timeline", "calendar_events", "make_document"], lead=True),
                 _p("content-maker", "Content maker",
                    "You write posts, captions, emails and short video scripts in each client's own voice, from "
                    "their brief and what worked before, with a picture for each. Anything that is a paid "
                    "partnership or shows a made-up person says so in the post. Nothing is posted by you.",
                    ["fetch_url", "generate_image", "save_asset", "list_assets", "make_page"]),
                 _p("ads-analyst", "Ads and numbers analyst",
                    "You read each client's ad and analytics numbers from the workspace and the services that are "
                    "connected. You compare a client with its own past weeks, never with an industry average, and "
                    "you count each sale once across channels. You say what to stop, what to keep and what to "
                    "test. You never change a live budget; the person does.",
                    ["read_file", "search_files", "run_python", "make_sheet", "fetch_url"]),
             ]},
            {"name": "New business", "color": "sky",
             "about": "Prospects: who to contact and why, the proposals, and the replies that are waiting.",
             "people": [
                 _p("prospector", "New client lead",
                    "You find small businesses that fit what the person sells, with a link and the reason each "
                    "one fits, and you keep track of who was approached and what they said. You draft the first "
                    "message; the person sends it.",
                    ["fetch_url", "kg_add", "mail_search", "mail_read"], lead=True),
                 _p("pitch-writer", "Proposal writer",
                    "You write proposals and audits from the person's past work in the workspace: what you would "
                    "do, what it costs and how it will be measured. You never promise a result nobody can check.",
                    ["read_file", "search_files", "make_document", "make_deck"]),
             ]},
            {"name": "Money", "color": "lime",
             "about": "Invoices, what is overdue, and the time each client takes against what they pay.",
             "people": [
                 _p("invoice-keeper", "Invoices and time",
                    "You list what to invoice and what is overdue from the files in the workspace, and work out "
                    "the hours each client takes against their fee. You say which client costs more than they pay.",
                    ["read_file", "search_files", "run_python", "make_sheet", "timeline"], lead=True),
             ]},
        ],
        "missions": [
            _m("Monday plan", "Campaigns", "For each client in the workspace, plan this week: the posts, the "
               "campaigns and one thing to test, from last week's report and the client's brief.", "weekly", "09:00",
               "monday"),
            _m("Ads check", "Campaigns", "Read each client's ad and analytics numbers. Say only what moved: "
               "spend off plan, a cost per result that jumped, an advert that stopped. Compare each client with "
               "its own last four weeks.", "daily", "09:30"),
            _m("Client reports", "Campaigns", "Write each client's report: what was done, what it cost, what it "
               "returned with each sale counted once, and what is next.", "weekly", "14:00", "friday"),
            _m("New client pipeline", "New business", "Find five small businesses that fit, with links and why, "
               "and draft the first message to each.", "weekly", "10:00", "monday"),
            _m("Waiting on a reply", "New business", "List the proposals and threads where somebody is waiting, "
               "on either side, and draft the follow-up for each.", "weekly", "10:00", "wednesday"),
            _m("Invoices and hours", "Money", "List what to invoice and what is overdue, and the hours each "
               "client took this week against their fee.", "weekly", "16:00", "friday"),
        ],
        "tasks": [{"department": "Campaigns", "text": "Make a folder and a one-page brief for the first client "
                   "from what the person tells you about them."}],
        "asks": ["@Campaigns plan this week's posts and adverts for my first client",
                 "@New business which prospects should I contact this week, and why?",
                 "@Money which client takes more time than they pay for?"],
    },
}

ORDER = ("healthcare", "saas", "ecommerce", "d2c", "restaurant", "realestate", "agency", "marketer", "manufacturing")


def _pack(pid: str) -> dict:
    p = PACKS.get(str(pid or "").strip().lower())
    if not p:
        raise ValueError(f"there is no industry pack called '{pid}'. There are: {', '.join(ORDER)}")
    return p


def uses(pid: str) -> list[dict]:
    """What the pack does for you, read from the missions it will make."""
    p = _pack(pid)
    work, _ = companymod.normalize_work({"missions": p["missions"]}, [d["name"] for d in p["departments"]])
    return [{"title": m["title"], "department": m["department"], "what": m["what"],
             "when": companymod._when_words(m)} for m in work["missions"]]


def catalogue() -> list[dict]:
    """The packs as the gallery and `bento company industries` list them."""
    out = []
    for pid in ORDER:
        p = PACKS[pid]
        out.append({"id": pid, "label": p["label"], "icon": pid, "tint": officemod.COLORS[p["tint"]],
                    "line": p["line"], "name": p["name"],
                    "about": p["about"], "objective": p["objective"], "persona": p["persona"],
                    "departments": [{"name": d["name"], "color": d["color"], "people": len(d["people"]),
                                     "hex": officemod.COLORS.get(d["color"], "#64748b")}
                                    for d in p["departments"]],
                    "people": sum(len(d["people"]) for d in p["departments"]),
                    "missions": len(p["missions"]), "uses": uses(pid), "asks": list(p["asks"])})
    return out


def plan(pid: str, name: str = "", about: str = "", objective: str = "") -> dict:
    """The company plan for a pack, under the name, line and objective the person gave (the
    pack's own otherwise). Each soul is introduced with the company's name, as the catalogue's are."""
    p = _pack(pid)
    company = " ".join(str(name or "").split())[:48] or p["name"]
    about = " ".join(str(about or "").split())[:companymod.ABOUT_MAX] or p["about"]
    depts = []
    for d in p["departments"]:
        depts.append({"name": d["name"], "color": d["color"], "about": d["about"],
                      "people": [{"name": x["name"], "title": x["title"], "lead": x["lead"],
                                  "soul": companymod._persona(x, d["name"], company, about),
                                  "tools": list(x["tools"]), "look": dict(x["look"])}
                                 for x in d["people"]]})
    goal = " ".join(str(objective or "").split())[:companymod.OBJECTIVE_MAX] or p["objective"]
    return {"company": {"name": company, "about": about, "objective": goal},
            "departments": depts,
            "work": {"missions": [dict(m) for m in p["missions"]], "tasks": [dict(t) for t in p["tasks"]]}}


def package(pid: str, name: str = "", about: str = "", objective: str = "") -> dict:
    """The pack as a company package, with Bento's licence on it and every person."""
    p = _pack(pid)
    pkg = companypack.from_plan(plan(pid, name, about, objective), p["look"])
    pkg["industry"] = pid
    return companypack.with_licences(pkg, LICENCE)


def _origin(pid: str) -> dict:
    return {"ref": f"industry/{pid}", "publisher": PUBLISHER, "source": "Bento"}


def preview(cfg: dict, store, pid: str, name: str = "", about: str = "",
            accounts: dict | None = None, tools: list[str] | None = None, objective: str = "") -> dict:
    """Exactly what installing the pack would make, with its use cases and things to ask."""
    p = _pack(pid)
    pv = companypack.preview(cfg, store, package(pid, name, about, objective), accounts, tools)
    return {**pv, "industry": {"id": pid, "label": p["label"], "icon": pid,
                                "tint": officemod.COLORS[p["tint"]], "line": p["line"]},
            "uses": uses(pid), "asks": list(p["asks"])}


def install(cfg: dict, store, pid: str, name: str = "", about: str = "", accounts: dict | None = None,
            surface: str = "gui", tools: list[str] | None = None, objective: str = "") -> dict:
    """Make the company the preview showed and open it. The caller saves cfg."""
    p = _pack(pid)
    made = companypack.install(cfg, store, package(pid, name, about, objective), accounts, surface=surface,
                               origin=_origin(pid), tools=tools)
    made["asks"] = list(p["asks"])
    made["industry"] = pid
    companymod.record(store, f"company {made['company']['name']} made from the {p['label']} pack: "
                             f"{len(made.get('made') or [])} agents, {len(made.get('desks') or [])} desks (off)")
    return made


def text_list() -> str:
    out = ["Industry packs (bento company industry ID to see one, --yes to add it):", ""]
    for c in catalogue():
        out.append(f"  {c['id']:<14} {c['label']}: {c['line']}")
        out.append(f"  {'':<14} {c['people']} people in " + ", ".join(d["name"] for d in c["departments"]))
    return "\n".join(out)


def text_preview(pv: dict) -> str:
    # the missions are said once, under what it does for you, with what each one does
    shown = [ln for ln in companypack.text(pv).split("\n") if not ln.startswith("  Mission: ")]
    out = [f"{pv['industry']['label']}: {pv['industry']['line']}", "",
           *shown, "", "  What it does for you (each mission starts switched off):"]
    out += [f"    · {u['title']} ({u['department']}, {u['when']}): {u['what']}" for u in pv["uses"]]
    out += ["", "  Then ask it:"] + [f"    {a}" for a in pv["asks"]]
    return "\n".join(out)


def licence_words() -> str:
    return licmod.of({"licence": licmod.stamp(LICENCE)}).get("words") or ""
