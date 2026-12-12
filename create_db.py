import os  # Python's built-in file and folder tools; used below to make the instance folder
from app import app, \
    db  # the Flask app (its settings tell SQLAlchemy where lukelli.db lives) and the database object from models.py
# Every table in models.py, so this file can add starting rows to each one (same as the Module 10 sample importing Major, User, Student)
from models import CustomerRecord, QuoteRequest, PricingRule, QuoteAppliedPricingRule, QuoteDeposit, \
    MerchandiseInventoryRecord, MerchandiseOrder, MerchandiseOrderItem, MerchandisePayment, \
    CustomerReview, ChatbotKnowledgeBase, ChatbotRecord, User
from werkzeug.security import \
    generate_password_hash  # scrambles a password one-way so only the hash is saved (Module 10: Hashing Passwords)
from datetime import \
    datetime as dt  # turns date text like '2026-10-18' into real dates with dt.strptime (same as birth_date in the Module 10 sample)

# Run this file once (python create_db.py) to build instance/lukelli.db from models.py and fill it with starting records
# Every value below comes from the sample data already shown on our Benchmark 2 pages, so the pages and database match
# app_context() lets this file use the app's database settings outside of a web request
with app.app_context():
    # Does the Module 9 PythonAnywhere step "Create an instance directory if not already there" in code,
    # since the instance folder is not on GitHub and create_db.py fails without it
    os.makedirs(app.instance_path, exist_ok=True)  # exist_ok=True: does nothing if the folder is already there

    # Delete every table and rebuild them from models.py (this also erases any records added while testing)
    db.drop_all()
    db.create_all()

    # ---------- CustomerRecord ----------
    # Initial loading of customers (from quote-status, quote-portal, admin-quote, and admin-order-details)
    # Loaded first because quotes, orders, and reviews point to a customer_id; ids are assigned in this order (1, 2, 3)
    customers = [
        {'customer_f_name': 'Maya', 'customer_l_name': 'Reynolds', 'customer_email': 'maya.reynolds@example.com',
         'customer_password_hash': generate_password_hash('customer_password', method='pbkdf2:sha256'),
         'customer_address': '1250 9th Street NW, Suite 400, Washington, DC 20001', 'customer_phone': '(202) 555-0164'},
        {'customer_f_name': 'Priya', 'customer_l_name': 'Shah', 'customer_email': 'priya.shah@example.com',
         'customer_password_hash': generate_password_hash('customer_password', method='pbkdf2:sha256'),
         'customer_address': None, 'customer_phone': '(301) 555-0142'},
        # None = no address yet (her quote keeps its own installation address)
        {'customer_f_name': 'Michael', 'customer_l_name': 'Brooks',
         'customer_email': 'michael.brooks@example.com',
         'customer_password_hash': generate_password_hash('customer_password', method='pbkdf2:sha256'),
         'customer_address': '6812 Old Dominion Drive, McLean, VA 22101', 'customer_phone': '(703) 555-0148'}
    ]

    # Turn each dictionary into a CustomerRecord row and save it
    for each_customer in customers:
        print(f'{each_customer["customer_f_name"]} {each_customer["customer_l_name"]} inserted into customer_record')
        a_customer = CustomerRecord(customer_f_name=each_customer["customer_f_name"],
                                    customer_l_name=each_customer["customer_l_name"],
                                    customer_email=each_customer["customer_email"],
                                    customer_password_hash=each_customer["customer_password_hash"],
                                    customer_address=each_customer["customer_address"],
                                    customer_phone=each_customer["customer_phone"])
        db.session.add(a_customer)  # stages the new row
        db.session.commit()  # saves it to lukelli.db

    # ---------- User ----------
    # Initial loading of users (one login per role for the shared /login page)
    # Every customer gets a User row, since the SOW has customers create an account when they submit a quote or check out
    # 'customer' is the designated demo login (Maya Reynolds, the customer signed in on our customer pages);
    # Priya and Michael use their email as their username; each email matches that customer's CustomerRecord
    users = [
        # Owner Login
        {'username': 'owner', 'email': 'luka@lukelli.com', 'first_name': 'Luka', 'last_name': 'Nikolava',
         'password': generate_password_hash('owner_password', method='pbkdf2:sha256'), 'role': 'OWNER'},
        # Employee Login
        {'username': 'employee', 'email': 'jordan@lukelli.com', 'first_name': 'Jordan', 'last_name': 'Ellis',
         'password': generate_password_hash('employee_password', method='pbkdf2:sha256'), 'role': 'EMPLOYEE'},
        # Customer Login
        {'username': 'customer', 'email': 'maya.reynolds@example.com', 'first_name': 'Maya', 'last_name': 'Reynolds',
         'password': generate_password_hash('customer_password', method='pbkdf2:sha256'), 'role': 'CUSTOMER'},
        # Sample Customers
        {'username': 'priya.shah@example.com', 'email': 'priya.shah@example.com', 'first_name': 'Priya',
         'last_name': 'Shah',
         'password': generate_password_hash('customer_password', method='pbkdf2:sha256'), 'role': 'CUSTOMER'},
        {'username': 'michael.brooks@example.com', 'email': 'michael.brooks@example.com',
         'first_name': 'Michael',
         'last_name': 'Brooks', 'password': generate_password_hash('customer_password', method='pbkdf2:sha256'),
         'role': 'CUSTOMER'}
    ]

    # Turn each dictionary into a User row and save it
    for each_user in users:
        print(f'{each_user["username"]} inserted into user')
        a_user = User(username=each_user["username"], email=each_user["email"], first_name=each_user["first_name"],
                      last_name=each_user["last_name"], password=each_user["password"], role=each_user["role"])
        db.session.add(a_user)
        db.session.commit()

    # ---------- PricingRule ----------
    # Initial loading of pricing rules (from pricing-rules.html); ids are assigned in this order (1 to 11)
    pricing_rules = [
        {'pricing_rule_type': 'Dimension', 'pricing_rule_description': 'Base rate per square foot',
         'pricing_rule_rate': 60.00},  # 1
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'Natural Wood', 'pricing_rule_rate': 1.00},  # 2
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'Stained Wood', 'pricing_rule_rate': 1.10},  # 3
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'Black', 'pricing_rule_rate': 1.15},  # 4
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'White', 'pricing_rule_rate': 0.90},  # 5
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'Blue', 'pricing_rule_rate': 1.00},  # 6
        {'pricing_rule_type': 'Material', 'pricing_rule_description': 'Custom', 'pricing_rule_rate': 1.00},  # 7
        {'pricing_rule_type': 'Detail', 'pricing_rule_description': 'Pattern - Linear Fin / Waveform',
         'pricing_rule_rate': 0.00},  # 8
        {'pricing_rule_type': 'Detail', 'pricing_rule_description': 'Pattern - Ripple', 'pricing_rule_rate': 6.00},  # 9
        {'pricing_rule_type': 'Detail', 'pricing_rule_description': 'Pattern - Faceted', 'pricing_rule_rate': 12.00},
        # 10
        {'pricing_rule_type': 'Detail', 'pricing_rule_description': 'Travel - more than 30 mi from Bethesda',
         'pricing_rule_rate': 1.08}  # 11
    ]

    # Turn each dictionary into a PricingRule row and save it
    for each_rule in pricing_rules:
        print(f'{each_rule["pricing_rule_description"]} inserted into pricing_rule')
        a_rule = PricingRule(pricing_rule_type=each_rule["pricing_rule_type"],
                             pricing_rule_description=each_rule["pricing_rule_description"],
                             pricing_rule_rate=each_rule["pricing_rule_rate"])
        db.session.add(a_rule)
        db.session.commit()

    # ---------- QuoteRequest ----------
    # Initial loading of quotes (from admin-quotes, admin-quote, quote-status, quote-portal, and deposit-confirmation)
    # One quote per stage the owner and customer act on: Pending Review (1048, 1050), Approved (1047), and Paid (1049)
    # quote_request_id is set to the quote number shown on our pages (e.g., 1050 = Q-1050), so each link opens the matching quote
    # (fixes the Benchmark 2 feedback where selecting Q-1050 opened a page labeled Q-1048); new quotes then continue at Q-1052
    # Q-1041 to Q-1046 and Q-1051 are extra sample history (July to November) so the Analytics Dashboard has every status
    # and month to show; estimate = sq ft x ($60.00 x material rate + pattern rate), the same formula as the quotes above
    # quote_owner_viewed_date: when the owner last opened the quote, so older activity doesn't show as a new notification
    quotes = [
        {'quote_request_id': 1041, 'quote_request_date': dt.strptime('2026-07-14 11:30', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '9 x 8 ft (72 sq ft)', 'quote_materials': 'Natural Wood',
         'quote_details': 'Service type: Commercial; Design pattern: Ripple; Installation address: 6812 Old Dominion Drive, McLean, VA 22101; Customization notes: Feature wall behind the reception desk; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 4752.00,
         'quote_approved_amount': 4800.00, 'quote_status': 'Paid',
         'quote_decision_date': dt.strptime('2026-07-29 10:05', '%Y-%m-%d %H:%M'), 'customer_id': 3,
         'quote_owner_viewed_date': dt.strptime('2026-07-30 09:00', '%Y-%m-%d %H:%M')},
        {'quote_request_id': 1042, 'quote_request_date': dt.strptime('2026-08-03 15:20', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '10 x 8 ft (80 sq ft)', 'quote_materials': 'White',
         'quote_details': 'Service type: Residential; Design pattern: Waveform; Installation address: 4410 Wisconsin Ave NW, Washington, DC 20016; Customization notes: Bedroom wall behind the headboard; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 4320.00,
         'quote_approved_amount': 4320.00, 'quote_status': 'Declined',
         'quote_decision_date': dt.strptime('2026-08-18 16:40', '%Y-%m-%d %H:%M'), 'customer_id': 2,
         'quote_owner_viewed_date': dt.strptime('2026-08-19 09:00', '%Y-%m-%d %H:%M')},
        {'quote_request_id': 1043, 'quote_request_date': dt.strptime('2026-08-21 09:45', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '12 x 10 ft (120 sq ft)', 'quote_materials': 'Black',
         'quote_details': 'Service type: Commercial; Design pattern: Faceted; Installation address: 6812 Old Dominion Drive, McLean, VA 22101; Customization notes: Conference room wall; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 9720.00,
         'quote_approved_amount': 9500.00, 'quote_status': 'Paid',
         'quote_decision_date': dt.strptime('2026-09-08 11:20', '%Y-%m-%d %H:%M'), 'customer_id': 3,
         'quote_owner_viewed_date': dt.strptime('2026-09-09 09:00', '%Y-%m-%d %H:%M')},
        {'quote_request_id': 1044, 'quote_request_date': dt.strptime('2026-09-10 13:10', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '8 x 8 ft (64 sq ft)', 'quote_materials': 'Stained Wood',
         'quote_details': 'Service type: Residential; Design pattern: Ripple; Installation address: 4410 Wisconsin Ave NW, Washington, DC 20016; Customization notes: Entryway accent wall; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 4608.00,
         'quote_approved_amount': 4608.00, 'quote_status': 'Declined',
         'quote_decision_date': dt.strptime('2026-09-25 09:30', '%Y-%m-%d %H:%M'), 'customer_id': 2,
         'quote_owner_viewed_date': dt.strptime('2026-09-26 09:00', '%Y-%m-%d %H:%M')},
        # Accepted on Nov 20 with its 30% deposit still Pending at PayPal, so the owner has not opened it since (a new notification)
        {'quote_request_id': 1045, 'quote_request_date': dt.strptime('2026-09-24 10:15', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '11 x 9 ft (99 sq ft)', 'quote_materials': 'Blue',
         'quote_details': 'Service type: Commercial; Design pattern: Waveform; Installation address: 6812 Old Dominion Drive, McLean, VA 22101; Customization notes: Lobby wall facing the entrance; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 5940.00,
         'quote_approved_amount': 5940.00, 'quote_status': 'Accepted',
         'quote_decision_date': dt.strptime('2026-11-20 15:10', '%Y-%m-%d %H:%M'), 'customer_id': 3},
        # The owner asked a question (saved in quote_details the same way the adminQuote route saves it)
        {'quote_request_id': 1046, 'quote_request_date': dt.strptime('2026-10-02 17:05', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '10 x 9 ft (90 sq ft)', 'quote_materials': 'Custom',
         'quote_details': 'Service type: Residential; Design pattern: Faceted; Installation address: 4410 Wisconsin Ave NW, Washington, DC 20016; Customization notes: Living room wall in a custom gray stain; Over 30 miles from Bethesda: No; Owner question: Could you send a photo of the wall showing the outlets and light switches?',
         'quote_automated_estimate': 6480.00,
         'quote_approved_amount': None, 'quote_status': 'Additional Information Required',
         'quote_decision_date': None, 'customer_id': 2,
         'quote_owner_viewed_date': dt.strptime('2026-10-04 10:00', '%Y-%m-%d %H:%M')},
        {'quote_request_id': 1047, 'quote_request_date': dt.strptime('2026-10-06', '%Y-%m-%d'),
         'quote_dimensions': '60 sq ft', 'quote_materials': 'Natural Wood',
         'quote_details': 'Design pattern: Faceted', 'quote_automated_estimate': 4320.00,
         'quote_approved_amount': 4320.00, 'quote_status': 'Approved', 'quote_decision_date': None, 'customer_id': 1},
        {'quote_request_id': 1048, 'quote_request_date': dt.strptime('2026-10-09 10:24', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '12 x 9 ft (108 sq ft)', 'quote_materials': 'Black',
         'quote_details': 'Service type: Residential; Design pattern: Waveform; Installation address: 4410 Wisconsin Ave NW, Washington, DC 20016; Customization notes: Would like the panel to run behind the TV wall.; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 7452.00,
         'quote_approved_amount': None, 'quote_status': 'Pending Review', 'quote_decision_date': None,
         'customer_id': 2},
        {'quote_request_id': 1049, 'quote_request_date': dt.strptime('2026-10-12', '%Y-%m-%d'),
         'quote_dimensions': '10 x 8 ft (80 sq ft)', 'quote_materials': 'Stained Wood',
         'quote_details': 'Service type: Commercial; Design pattern: Waveform; Installation address: 1250 9th Street NW, Suite 400, Washington, DC 20001; Customization notes: Accent wall for the meeting room; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 5280.00,
         # accepted and paid in the same step (Accept and Pay Deposit), so the decision date is the deposit date
         'quote_approved_amount': 5400.00, 'quote_status': 'Paid',
         'quote_decision_date': dt.strptime('2026-10-27 09:12', '%Y-%m-%d %H:%M'), 'customer_id': 1},
        # 14 x 9 ft: quote-status shows 126 sq ft, and the Pricing Rules estimate check uses 14 x 9 ft for the same $8,694.00
        {'quote_request_id': 1050, 'quote_request_date': dt.strptime('2026-10-18 14:05', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '14 x 9 ft (126 sq ft)', 'quote_materials': 'Black',
         'quote_details': 'Design pattern: Waveform', 'quote_automated_estimate': 8694.00,
         'quote_approved_amount': None, 'quote_status': 'Pending Review', 'quote_decision_date': None,
         'customer_id': 1},
        {'quote_request_id': 1051, 'quote_request_date': dt.strptime('2026-11-21 13:40', '%Y-%m-%d %H:%M'),
         'quote_dimensions': '13 x 9 ft (117 sq ft)', 'quote_materials': 'Natural Wood',
         'quote_details': 'Service type: Commercial; Design pattern: Waveform; Installation address: 6812 Old Dominion Drive, McLean, VA 22101; Customization notes: Second-floor break room wall; Over 30 miles from Bethesda: No',
         'quote_automated_estimate': 7020.00,
         'quote_approved_amount': None, 'quote_status': 'Pending Review', 'quote_decision_date': None, 'customer_id': 3}
    ]

    # Turn each dictionary into a QuoteRequest row and save it
    for each_quote in quotes:
        print(f'Q-{each_quote["quote_request_id"]} inserted into quote_request')
        a_quote = QuoteRequest(quote_request_date=each_quote["quote_request_date"],
                               quote_dimensions=each_quote["quote_dimensions"],
                               quote_materials=each_quote["quote_materials"],
                               quote_details=each_quote["quote_details"],
                               quote_automated_estimate=each_quote["quote_automated_estimate"],
                               customer_id=each_quote["customer_id"])
        # __init__ starts every quote as a new Pending Review request, so the values from later steps are set here
        a_quote.quote_request_id = each_quote["quote_request_id"]
        a_quote.quote_approved_amount = each_quote["quote_approved_amount"]
        a_quote.quote_status = each_quote["quote_status"]
        a_quote.quote_decision_date = each_quote["quote_decision_date"]
        # .get returns None when a quote has no quote_owner_viewed_date (the owner hasn't opened it yet)
        a_quote.quote_owner_viewed_date = each_quote.get("quote_owner_viewed_date")
        db.session.add(a_quote)
        db.session.commit()

    # ---------- QuoteAppliedPricingRule ----------
    # Initial loading of the pricing rules applied to each quote: base rate + material + pattern
    # No travel rule on any quote: each estimate above equals sq ft x ($60.00 x material + pattern) with no x 1.08 travel factor
    # pricing_rule_id uses the numbers from the pricing_rules list above; applied_pricing copies that rule's rate at the time
    applied_pricing_rules = [
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1041},
        {'applied_pricing': 1.00, 'pricing_rule_id': 2, 'quote_request_id': 1041},
        {'applied_pricing': 6.00, 'pricing_rule_id': 9, 'quote_request_id': 1041},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1042},
        {'applied_pricing': 0.90, 'pricing_rule_id': 5, 'quote_request_id': 1042},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1042},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1043},
        {'applied_pricing': 1.15, 'pricing_rule_id': 4, 'quote_request_id': 1043},
        {'applied_pricing': 12.00, 'pricing_rule_id': 10, 'quote_request_id': 1043},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1044},
        {'applied_pricing': 1.10, 'pricing_rule_id': 3, 'quote_request_id': 1044},
        {'applied_pricing': 6.00, 'pricing_rule_id': 9, 'quote_request_id': 1044},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1045},
        {'applied_pricing': 1.00, 'pricing_rule_id': 6, 'quote_request_id': 1045},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1045},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1046},
        {'applied_pricing': 1.00, 'pricing_rule_id': 7, 'quote_request_id': 1046},
        {'applied_pricing': 12.00, 'pricing_rule_id': 10, 'quote_request_id': 1046},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1051},
        {'applied_pricing': 1.00, 'pricing_rule_id': 2, 'quote_request_id': 1051},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1051},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1047},
        {'applied_pricing': 1.00, 'pricing_rule_id': 2, 'quote_request_id': 1047},
        {'applied_pricing': 12.00, 'pricing_rule_id': 10, 'quote_request_id': 1047},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1048},
        {'applied_pricing': 1.15, 'pricing_rule_id': 4, 'quote_request_id': 1048},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1048},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1049},
        {'applied_pricing': 1.10, 'pricing_rule_id': 3, 'quote_request_id': 1049},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1049},
        {'applied_pricing': 60.00, 'pricing_rule_id': 1, 'quote_request_id': 1050},
        {'applied_pricing': 1.15, 'pricing_rule_id': 4, 'quote_request_id': 1050},
        {'applied_pricing': 0.00, 'pricing_rule_id': 8, 'quote_request_id': 1050}
    ]

    # Turn each dictionary into a QuoteAppliedPricingRule row and save it
    for each_applied_rule in applied_pricing_rules:
        print(
            f'Rule {each_applied_rule["pricing_rule_id"]} for Q-{each_applied_rule["quote_request_id"]} inserted into quote_applied_pricing_rule')
        an_applied_rule = QuoteAppliedPricingRule(applied_pricing=each_applied_rule["applied_pricing"],
                                                  pricing_rule_id=each_applied_rule["pricing_rule_id"],
                                                  quote_request_id=each_applied_rule["quote_request_id"])
        db.session.add(an_applied_rule)
        db.session.commit()

    # ---------- QuoteDeposit ----------
    # Initial loading of deposits (from deposit-confirmation: Q-1049's 30% deposit, approved by PayPal)
    # plus the sample history: Q-1041 and Q-1043 (Paid, approved deposits) and Q-1045 (Accepted, deposit still Pending);
    # each deposit is 30% of the quote's approved amount
    deposits = [
        {'deposit_amount': 1440.00, 'deposit_status': 'Approved',
         'deposit_date': dt.strptime('2026-07-29 10:08', '%Y-%m-%d %H:%M'),
         'quote_request_id': 1041},
        {'deposit_amount': 2850.00, 'deposit_status': 'Approved',
         'deposit_date': dt.strptime('2026-09-08 11:22', '%Y-%m-%d %H:%M'),
         'quote_request_id': 1043},
        {'deposit_amount': 1782.00, 'deposit_status': 'Pending',
         'deposit_date': dt.strptime('2026-11-20 15:12', '%Y-%m-%d %H:%M'),
         'quote_request_id': 1045},
        {'deposit_amount': 1620.00, 'deposit_status': 'Approved',
         'deposit_date': dt.strptime('2026-10-27 09:15', '%Y-%m-%d %H:%M'),
         'quote_request_id': 1049}
    ]

    # Turn each dictionary into a QuoteDeposit row and save it
    for each_deposit in deposits:
        print(f'Deposit for Q-{each_deposit["quote_request_id"]} inserted into quote_deposit')
        a_deposit = QuoteDeposit(deposit_amount=each_deposit["deposit_amount"],
                                 deposit_date=each_deposit["deposit_date"],
                                 quote_request_id=each_deposit["quote_request_id"])
        a_deposit.deposit_status = each_deposit[
            "deposit_status"]  # __init__ starts every deposit as Pending, so the PayPal result is set here
        db.session.add(a_deposit)
        db.session.commit()

    # ---------- MerchandiseInventoryRecord ----------
    # Initial loading of products (the 3 products in the store); ids are assigned in this order (1, 2, 3)
    # Each product carries every field shown on the customer product page (description, dimensions, materials);
    # dimensions come from the product name or the company-info FAQ; descriptions and materials are placeholders
    # written from the product photos and the site's wording until Lukelli provides its own; an empty '' field is filled in by the owner on Edit Product
    products = [
        {'merch_product_name': 'Sound Wave Floating Shelf', 'merch_product_type': 'Furniture',
         'merch_stock_quantity': 0, 'merch_product_status': 'Active', 'merch_price': 149.99,
         'merch_product_description': 'A wall-mounted floating shelf shaped like a sound wave, built from rows of '
                                      'curved wooden fins that rise and fall beneath a flat top for books and decor. '
                                      'Crafted with the same quality and care as our custom accent walls.',
         'merch_product_dimensions': '58 x 15 in',
         'merch_product_materials': 'Natural wood',
         'merch_product_photo': 'sound-wave-floating-shelf.jpg'},  # 1
        {'merch_product_name': 'Sound Diffusing Panel', 'merch_product_type': 'Wall Decor',
         'merch_stock_quantity': 2, 'merch_product_status': 'Active', 'merch_price': 129.99,
         'merch_product_description': 'A square wall panel made of wooden blocks set at different depths, adding '
                                      'texture to a room while helping scatter sound for a softer, less echoey space.',
         'merch_product_dimensions': '',
         'merch_product_materials': 'Black-finished wood',
         'merch_product_photo': 'sound-diffusing-panel.jpg'},  # 2
        {'merch_product_name': 'Wall Mounted Mirror (20 x 20 in)', 'merch_product_type': 'Wall Decor',
         'merch_stock_quantity': 3, 'merch_product_status': 'Active', 'merch_price': 129.99,
         'merch_product_description': 'A square mirror made of individual mirrored tiles set at slightly different '
                                      'depths, creating a dimensional look that reflects light around the room.',
         'merch_product_dimensions': '20 x 20 in',
         'merch_product_materials': 'Mirrored glass tiles',
         'merch_product_photo': 'wall-mounted-mirror.jpg'}  # 3
    ]

    # Turn each dictionary into a MerchandiseInventoryRecord row and save it
    for each_product in products:
        print(f'{each_product["merch_product_name"]} inserted into merchandise_inventory_record')
        a_product = MerchandiseInventoryRecord(merch_product_name=each_product["merch_product_name"],
                                               merch_product_type=each_product["merch_product_type"],
                                               merch_stock_quantity=each_product["merch_stock_quantity"],
                                               merch_product_status=each_product["merch_product_status"],
                                               merch_price=each_product["merch_price"],
                                               merch_product_description=each_product["merch_product_description"],
                                               merch_product_dimensions=each_product["merch_product_dimensions"],
                                               merch_product_materials=each_product["merch_product_materials"],
                                               merch_product_photo=each_product[
                                                   "merch_product_photo"])  # file name only; image is in static/images/products
        db.session.add(a_product)
        db.session.commit()

    # ---------- MerchandiseOrder ----------
    # Initial loading of orders (Maya's order from order-confirmation; Michael's order from admin-order-details)
    # merchandise_order_id is set to the order number shown on our pages, so each link opens the matching order; new orders continue at 2090
    # Order 1027 was placed and paid in the same checkout, so its order date is its payment date
    # merch_shipping_address is the address each order was shipped to, saved with the order itself (the same address shown
    # on that order's page), so a later change to the customer's address does not change where an earlier order was sent
    # Orders 2083-2086, 2088, and 2089 are extra sample history (July to November) so the Analytics Dashboard has monthly sales;
    # merch_order_owner_viewed_date: when the owner last opened the order, so older orders don't show as new notifications
    orders = [
        {'merchandise_order_id': 2083, 'merch_order_date': dt.strptime('2026-07-08 18:30', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '1250 9th Street NW, Suite 400, Washington, DC 20001', 'customer_id': 1,
         'merch_order_owner_viewed_date': dt.strptime('2026-07-09 09:00', '%Y-%m-%d %H:%M')},
        {'merchandise_order_id': 2084, 'merch_order_date': dt.strptime('2026-08-12 12:05', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '6812 Old Dominion Drive, McLean, VA 22101', 'customer_id': 3,
         'merch_order_owner_viewed_date': dt.strptime('2026-08-13 09:00', '%Y-%m-%d %H:%M')},
        {'merchandise_order_id': 2085, 'merch_order_date': dt.strptime('2026-08-29 09:47', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '1250 9th Street NW, Suite 400, Washington, DC 20001', 'customer_id': 1,
         'merch_order_owner_viewed_date': dt.strptime('2026-08-30 09:00', '%Y-%m-%d %H:%M')},
        {'merchandise_order_id': 2086, 'merch_order_date': dt.strptime('2026-09-16 19:22', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '1250 9th Street NW, Suite 400, Washington, DC 20001', 'customer_id': 1,
         'merch_order_owner_viewed_date': dt.strptime('2026-09-17 09:00', '%Y-%m-%d %H:%M')},
        {'merchandise_order_id': 2088, 'merch_order_date': dt.strptime('2026-11-06 11:15', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '6812 Old Dominion Drive, McLean, VA 22101', 'customer_id': 3,
         'merch_order_owner_viewed_date': dt.strptime('2026-11-07 09:00', '%Y-%m-%d %H:%M')},
        # Order 2089 is recent and the owner hasn't opened it yet, so it shows as a new order notification
        {'merchandise_order_id': 2089, 'merch_order_date': dt.strptime('2026-11-23 20:02', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '6812 Old Dominion Drive, McLean, VA 22101', 'customer_id': 3},
        {'merchandise_order_id': 1027, 'merch_order_date': dt.strptime('2026-10-27', '%Y-%m-%d'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '1250 9th Street NW, Suite 400, Washington, DC 20001', 'customer_id': 1},
        {'merchandise_order_id': 2087, 'merch_order_date': dt.strptime('2026-09-28 20:14', '%Y-%m-%d %H:%M'),
         'merch_order_status': 'Payment Confirmed',
         'merch_shipping_address': '6812 Old Dominion Drive, McLean, VA 22101', 'customer_id': 3}
    ]

    # Turn each dictionary into a MerchandiseOrder row and save it
    for each_order in orders:
        print(f'Order {each_order["merchandise_order_id"]} inserted into merchandise_order')
        an_order = MerchandiseOrder(merch_order_date=each_order["merch_order_date"],
                                    merch_shipping_address=each_order["merch_shipping_address"],
                                    customer_id=each_order["customer_id"])
        # __init__ starts every order as Order Received, so the order number and confirmed status are set here
        an_order.merchandise_order_id = each_order["merchandise_order_id"]
        an_order.merch_order_status = each_order["merch_order_status"]
        # .get returns None when an order has no merch_order_owner_viewed_date (the owner hasn't opened it yet)
        an_order.merch_order_owner_viewed_date = each_order.get("merch_order_owner_viewed_date")
        db.session.add(an_order)
        db.session.commit()

    # ---------- MerchandiseOrderItem ----------
    # Initial loading of order line items; merch_inventory_record_id uses the product numbers above (1 shelf, 2 panel, 3 mirror)
    order_items = [
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 3, 'merchandise_order_id': 2083},
        {'order_quantity': 2, 'order_price': 129.99, 'merch_inventory_record_id': 2, 'merchandise_order_id': 2084},
        {'order_quantity': 1, 'order_price': 149.99, 'merch_inventory_record_id': 1, 'merchandise_order_id': 2085},
        {'order_quantity': 1, 'order_price': 149.99, 'merch_inventory_record_id': 1, 'merchandise_order_id': 2086},
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 3, 'merchandise_order_id': 2086},
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 2, 'merchandise_order_id': 2088},
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 3, 'merchandise_order_id': 2089},
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 2, 'merchandise_order_id': 2089},
        {'order_quantity': 1, 'order_price': 129.99, 'merch_inventory_record_id': 3, 'merchandise_order_id': 1027},
        {'order_quantity': 2, 'order_price': 129.99, 'merch_inventory_record_id': 2, 'merchandise_order_id': 1027},
        {'order_quantity': 1, 'order_price': 149.99, 'merch_inventory_record_id': 1, 'merchandise_order_id': 2087},
        {'order_quantity': 2, 'order_price': 129.99, 'merch_inventory_record_id': 2, 'merchandise_order_id': 2087}
    ]

    # Turn each dictionary into a MerchandiseOrderItem row and save it
    for each_item in order_items:
        print(
            f'Product {each_item["merch_inventory_record_id"]} for order {each_item["merchandise_order_id"]} inserted into merchandise_order_item')
        an_item = MerchandiseOrderItem(order_quantity=each_item["order_quantity"],
                                       order_price=each_item["order_price"],
                                       merch_inventory_record_id=each_item["merch_inventory_record_id"],
                                       merchandise_order_id=each_item["merchandise_order_id"])
        db.session.add(an_item)
        db.session.commit()

    # ---------- MerchandisePayment ----------
    # Initial loading of payments (both approved by PayPal); payment_amount = items + $95.00 shipping + 6% tax, the checkout formula
    # Order 1027: $389.97 + $95.00 + $23.40 = $508.37 (matches order-confirmation)
    # Order 2087: $409.97 + $95.00 + $24.60 = $529.57 (admin-orders showed $584.57, which does not match its own items)
    # Sample history (same formula, each paid a few minutes after the order was placed):
    # 2083 and 2088: $129.99 + $95.00 + $7.80 = $232.79; 2084 and 2089: $259.98 + $95.00 + $15.60 = $370.58;
    # 2085: $149.99 + $95.00 + $9.00 = $253.99; 2086: $279.98 + $95.00 + $16.80 = $391.78
    payments = [
        {'payment_amount': 232.79, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-07-08 18:32', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2083},
        {'payment_amount': 370.58, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-08-12 12:07', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2084},
        {'payment_amount': 253.99, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-08-29 09:49', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2085},
        {'payment_amount': 391.78, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-09-16 19:24', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2086},
        {'payment_amount': 232.79, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-11-06 11:17', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2088},
        {'payment_amount': 370.58, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-11-23 20:04', '%Y-%m-%d %H:%M'), 'merchandise_order_id': 2089},
        {'payment_amount': 508.37, 'payment_status': 'Approved', 'payment_date': dt.strptime('2026-10-27', '%Y-%m-%d'),
         'merchandise_order_id': 1027},
        {'payment_amount': 529.57, 'payment_status': 'Approved',
         'payment_date': dt.strptime('2026-09-28 20:16', '%Y-%m-%d %H:%M'),
         'merchandise_order_id': 2087}
    ]

    # Turn each dictionary into a MerchandisePayment row and save it
    for each_payment in payments:
        print(f'Payment for order {each_payment["merchandise_order_id"]} inserted into merchandise_payment')
        a_payment = MerchandisePayment(payment_amount=each_payment["payment_amount"],
                                       payment_date=each_payment["payment_date"],
                                       merchandise_order_id=each_payment["merchandise_order_id"])
        a_payment.payment_status = each_payment[
            "payment_status"]  # __init__ starts every payment as Pending, so the PayPal result is set here
        db.session.add(a_payment)
        db.session.commit()

    # ---------- ChatbotKnowledgeBase ----------
    # Initial loading of the owner-approved FAQ answers and the business details (from company-info.html)
    # SOW Section 4.5: the knowledge base holds the Lukelli-approved information the chatbot answers from, covering the
    # brand, services, general pricing, materials, design process, customization options, service areas, and business
    # processes; the owner keeps it up to date on the Company Info page
    knowledge_base_entries = [
        # ----- Accent wall FAQs (type 'Accent Wall', Process 1.2 Answer Accent Wall Inquiries) -----
        # Brand and services
        {'chatbot_knowledge_topic': 'About Lukelli', 'chatbot_knowledge_question': 'What does Lukelli do?',
         'chatbot_knowledge_answer_text': 'Lukelli is a small, owner-operated woodworking studio in Bethesda, Maryland, run by '
                                          'Luka Nikolava. We design custom 3D parametric accent walls that are CNC-cut, '
                                          'finished by hand, and installed by Luka, and we sell ready-made pieces in our '
                                          'online store.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # Design process (the quote request -> owner review -> decision -> deposit -> build and install steps)
        {'chatbot_knowledge_topic': 'Design process',
         'chatbot_knowledge_question': 'How does a custom accent wall project work?',
         'chatbot_knowledge_answer_text': 'Submit a quote request with your wall size, material, design pattern, and location '
                                          'to get a preliminary estimate. Luka reviews it and approves your final quote, which '
                                          'you can accept, decline, or ask about on the Quote Status page. After you accept '
                                          'and pay the deposit, Luka builds your wall and arranges installation with you.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # General pricing (how a quote is priced, and the typical project range; never a price for a specific project)
        {'chatbot_knowledge_topic': 'Pricing', 'chatbot_knowledge_question': 'How is a quote priced?',
         'chatbot_knowledge_answer_text': '$60 per sq ft base, adjusted for material, design and location. Luka reviews and '
                                          'approves every estimate.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        {'chatbot_knowledge_topic': 'Project cost',
         'chatbot_knowledge_question': 'How much does an accent wall usually cost?',
         'chatbot_knowledge_answer_text': 'Most projects range from about $3,000 to $10,000, depending on wall size, material, '
                                          'design pattern, and location. Request a quote to get an estimate for your project.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # Deposit (30% of the approved amount, matching the amount charged when a quote is accepted)
        {'chatbot_knowledge_topic': 'Deposit', 'chatbot_knowledge_question': 'Do I need to pay a deposit?',
         'chatbot_knowledge_answer_text': 'Yes. When you accept an approved quote, you pay a deposit of 30% of the approved '
                                          'amount through PayPal on the Quote Status page. Luka then begins building your wall.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-27', '%Y-%m-%d')},
        # Business process: follow-up inquiry before deciding on a quote
        {'chatbot_knowledge_topic': 'Quote changes', 'chatbot_knowledge_question': 'Can I change my quote?',
         'chatbot_knowledge_answer_text': 'Yes. Before you accept or decline, you can send a follow-up inquiry on the Quote '
                                          'Status page to ask about changing your materials, measurements, or price.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # Materials (the same materials as the pricing rules)
        {'chatbot_knowledge_topic': 'Materials', 'chatbot_knowledge_question': 'Which materials do you offer?',
         'chatbot_knowledge_answer_text': 'Natural wood, stained wood, black, white, blue, or a custom color.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        # Design patterns (the four patterns on the Accent Walls page)
        {'chatbot_knowledge_topic': 'Design patterns',
         'chatbot_knowledge_question': 'What design patterns do you offer?',
         'chatbot_knowledge_answer_text': 'Linear Fin, Waveform, Ripple, and Faceted. You can see examples of each on our '
                                          'Accent Walls page.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # Customization options (SOW: requests beyond the standard options are reviewed and adjusted by the owner)
        {'chatbot_knowledge_topic': 'Customization', 'chatbot_knowledge_question': 'Can I customize my accent wall?',
         'chatbot_knowledge_answer_text': 'Yes. Every wall is made to order around your wall size, material, color, and '
                                          'design pattern. Requests beyond our standard options are reviewed by Luka, who '
                                          'may adjust the estimate.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},
        # Service area for installation (topic renamed from 'Service area' so it isn't confused with the business detail below)
        {'chatbot_knowledge_topic': 'Installation area', 'chatbot_knowledge_question': 'Do you install outside DC?',
         'chatbot_knowledge_answer_text': 'Yes. We install across DC, Maryland and Virginia. Sites more than 30 miles from '
                                          'Bethesda include a travel factor.',
         'chatbot_knowledge_type': 'Accent Wall',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-26', '%Y-%m-%d')},

        # ----- Store FAQs (type 'Merchandise', Process 2.2 Answer Merchandise Inquiries) -----
        # Product question (product name matches the store's 'Sound Wave Floating Shelf' exactly)
        {'chatbot_knowledge_topic': 'Products',
         'chatbot_knowledge_question': 'How big is the Sound Wave Floating Shelf?',
         'chatbot_knowledge_answer_text': '58 inches wide and 15 inches tall.',
         'chatbot_knowledge_type': 'Merchandise',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-20', '%Y-%m-%d')},
        # Shipping (no dollar amounts: the shipping fee and tax are shown at checkout)
        {'chatbot_knowledge_topic': 'Shipping', 'chatbot_knowledge_question': 'How are store orders shipped?',
         'chatbot_knowledge_answer_text': 'Store orders are shipped by a third-party carrier, which emails you the tracking '
                                          'information. Shipping and tax are added at checkout.',
         'chatbot_knowledge_type': 'Merchandise',
         'chatbot_knowledge_last_updated': dt.strptime('2026-11-23', '%Y-%m-%d')},

        # ----- Business details (from the Business details box on company-info.html) -----
        # Type 'Company Info' keeps them apart from the FAQ list, each topic matches its label in business_details in
        # app.py, and each question is worded the way a customer would ask the chatbot
        {'chatbot_knowledge_topic': 'Address', 'chatbot_knowledge_question': 'Where is Lukelli located?',
         'chatbot_knowledge_answer_text': '10427 Montrose Avenue, Bethesda, MD 20814',
         'chatbot_knowledge_type': 'Company Info',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        {'chatbot_knowledge_topic': 'Email', 'chatbot_knowledge_question': "What is Lukelli's email address?",
         'chatbot_knowledge_answer_text': 'info@lukelli.com', 'chatbot_knowledge_type': 'Company Info',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        {'chatbot_knowledge_topic': 'Phone', 'chatbot_knowledge_question': "What is Lukelli's phone number?",
         'chatbot_knowledge_answer_text': '(202) 960-0890', 'chatbot_knowledge_type': 'Company Info',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        {'chatbot_knowledge_topic': 'Hours', 'chatbot_knowledge_question': "What are Lukelli's business hours?",
         'chatbot_knowledge_answer_text': 'Mon-Fri, 9 AM - 5 PM', 'chatbot_knowledge_type': 'Company Info',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')},
        {'chatbot_knowledge_topic': 'Service area', 'chatbot_knowledge_question': 'What areas does Lukelli serve?',
         'chatbot_knowledge_answer_text': 'DC, Maryland & Virginia', 'chatbot_knowledge_type': 'Company Info',
         'chatbot_knowledge_last_updated': dt.strptime('2026-09-12', '%Y-%m-%d')}
    ]

    # Turn each dictionary into a ChatbotKnowledgeBase row and save it
    for each_entry in knowledge_base_entries:
        print(f'{each_entry["chatbot_knowledge_question"]} inserted into chatbot_knowledge_base')
        an_entry = ChatbotKnowledgeBase(chatbot_knowledge_topic=each_entry["chatbot_knowledge_topic"],
                                        chatbot_knowledge_question=each_entry["chatbot_knowledge_question"],
                                        chatbot_knowledge_answer_text=each_entry["chatbot_knowledge_answer_text"],
                                        chatbot_knowledge_type=each_entry["chatbot_knowledge_type"],
                                        chatbot_knowledge_last_updated=each_entry["chatbot_knowledge_last_updated"])
        db.session.add(an_entry)
        db.session.commit()

    # ---------- CustomerReview ----------
    # Initial loading of reviews (for the owner's Customer Reviews page); only customers who can leave a review get one:
    # Maya has a Paid quote (Q-1049) and a Payment Confirmed order (1027), and Michael has a Payment Confirmed order (2087);
    # Priya has no paid work yet, so she has no review. Each review is dated after the purchase it is for.
    # review types match the values the Leave a Review form sends ('Accent wall' or 'Merchandise')
    reviews = [
        {'customer_review_rating': 4, 'customer_review_date': dt.strptime('2026-10-03', '%Y-%m-%d'),
         'customer_review_type': 'Merchandise', 'customer_id': 3},
        {'customer_review_rating': 5, 'customer_review_date': dt.strptime('2026-10-31', '%Y-%m-%d'),
         'customer_review_type': 'Merchandise', 'customer_id': 1},
        {'customer_review_rating': 5, 'customer_review_date': dt.strptime('2026-11-14', '%Y-%m-%d'),
         'customer_review_type': 'Accent wall', 'customer_id': 1}
    ]

    # Turn each dictionary into a CustomerReview row and save it
    for each_review in reviews:
        print(
            f'{each_review["customer_review_rating"]}-star review from customer {each_review["customer_id"]} inserted into customer_review')
        a_review = CustomerReview(customer_review_rating=each_review["customer_review_rating"],
                                  customer_review_date=each_review["customer_review_date"],
                                  customer_review_type=each_review["customer_review_type"],
                                  customer_id=each_review["customer_id"])
        db.session.add(a_review)
        db.session.commit()

    # ChatbotRecord starts empty: there are no saved chatbot conversations yet; rows are added when customers use the chatbot
