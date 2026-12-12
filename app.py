import re  # reads the saved wall area (e.g., "126 sq ft") back out of a quote's dimensions text
import os  # os builds the folder path where uploaded product photos are saved (used by Add and Edit Product)
import requests  # sends the server-side PayPal API requests (Module 11)
import yagmail  # sends the confirmation emails and quote update emails through the team's Gmail account
from requests.auth import HTTPBasicAuth  # signs in to PayPal's API using the sandbox Client ID and Secret
from flask import Flask, render_template, request, redirect, url_for, \
    flash, \
    session  # Flask tools for creating the app, showing pages, reading forms, redirecting, showing messages, and remembering the cart
# Flask-Login tools (Module 10): LoginManager tracks who is logged in, login_user/logout_user sign a user in and out,
# @login_required blocks pages from anyone not logged in, and current_user is the user who is logged in right now
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import \
    check_password_hash  # checks the typed password against the hashed (scrambled) password saved in the database (used by the login route)
from werkzeug.security import \
    generate_password_hash  # scrambles a new guest's password before it is saved (used by checkout; Module 10: Hashing Passwords)
from werkzeug.utils import \
    secure_filename  # secure_filename cleans an uploaded photo's file name before it is saved (used by Add and Edit Product)
from authorize import \
    role_required  # @role_required decorator from authorize.py (Module 10): only lets certain roles (OWNER, EMPLOYEE, CUSTOMER) open a page
from models import *  # every table from models.py, plus the database connection (db)
from datetime import \
    datetime as dt  # dates and times (e.g., order, quote, and review dates); "as dt" is a shorter nickname
from flask import Flask, render_template, request, redirect, url_for, \
    flash, session, \
    jsonify  # jsonify sends the chatbot's answer back to the chat panel as JSON; Flask tools for creating the app, showing pages, reading forms, redirecting, showing messages, and remembering the cart
from datetime import \
    datetime as dt  # dates and times (e.g., order, quote, and review dates); "as dt" is a shorter nickname
from chatbot import \
    generate_chatbot_reply  # Ask Lukelli chatbot (chatbot.py): searches our database, then asks Gemini to write the answer
# Analytics Dashboard charts (Module 13): func counts or adds up rows in a database query, pandas holds the results
# in a table (DataFrame), and plotly.express turns that table into a chart
from sqlalchemy import func
import pandas as pd
import plotly.express as px

# basedir = Absolute file path to the project root directory containing app.py
# __file__ is this file (app.py), dirname gets the folder it's in, and abspath turns that into the full address
# Starting file paths from basedir means product photos save to the right folder both in PyCharm and on PythonAnywhere
basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)

# ---------- PayPal and Gmail ----------
# Supply private credentials through environment variables; keep them out of source control.
# The browser receives only the public PayPal client ID for rendering the payment button.
app.config['PAYPAL_API'] = os.environ.get('PAYPAL_API', 'https://api-m.sandbox.paypal.com/v2')
app.config['PAYPAL_CLIENT_ID'] = os.environ.get('PAYPAL_CLIENT_ID')
app.config['PAYPAL_SECRET'] = os.environ.get('PAYPAL_SECRET')
app.config['GMAIL_USER'] = os.environ.get('GMAIL_USER')
app.config['GMAIL_APP_PASSWORD'] = os.environ.get('GMAIL_APP_PASSWORD')

# Shared merchandise charges keep checkout and the order receipt using the same shipping fee and tax rate.
SHIPPING_FEE = 95.00
TAX_RATE = 0.06

# One example photo for each design pattern, shared by the quote request pages: Step 1 shows them as the design choices,
# and Wall Details and the Quote Request Confirmation show the photo of the design the customer chose
PATTERN_PHOTOS = {
    'Linear Fin': '/static/images/projects/white-wave-wall-office.jpg',
    'Waveform': '/static/images/projects/waveform-home-office.jpg',
    'Ripple': '/static/images/projects/ripple-home-office.jpg',
    'Faceted': '/static/images/projects/faceted-studio-wall.jpg'
}

# Database setup (SQLite file is kept in the instance folder; run create_db.py once to make it) --> Pulled from Module 9
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path,
                                                                    'lukelli.db')  # where the database file is (instance/lukelli.db)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # turns off an extra feature we don't use (saves memory)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or os.urandom(32)  # set SECRET_KEY in production

db.init_app(app)  # connects the database from models.py to this app

# Login manager setup (Module 10): tells Flask-Login which route is the login page and keeps track of who is logged in
login_manager = LoginManager()
login_manager.login_view = 'login'  # the one shared login page (login.html) for customers, the owner, and employees
login_manager.login_message = 'Please sign in to continue.'  # replaces Flask-Login's default "Please log in to access this page." to match the site's Sign In wording
login_manager.init_app(app)


# Flask-Login calls this on every page to find the logged-in user from the user_id it saved at login (Module 10)
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Folder where uploaded product photos are saved (static/images/products inside the project folder)
product_photo_folder = os.path.join(basedir, 'static', 'images', 'products')

# ---------- Chatbot ----------

# Ask Lukelli chatbot settings (Chatbot Integration slides). Supply the private key through the environment.
app.config['GEMINI_API_KEY'] = os.environ.get('GEMINI_API_KEY')
# Google no longer offers 2.5 to new API keys
# gemini-3.5-flash-lite (a fast, lightweight model suited to short chat replies)
app.config['GEMINI_MODEL'] = 'gemini-3.5-flash-lite'


# Ask Lukelli Chatbot API (/api/chatbot)
# Purpose: the chat panel (static/js/chatbot.js) sends the customer's question here, and this route sends back the answer
# POST only: the panel sends JSON (not a form), e.g. {"message": "Do you have mirrors?", "history": [...], "page_context": {...}}
# Returns JSON instead of a page, e.g. {"reply": "Yes! ..."}, which chatbot.js shows in the chat panel
# Every question and answer is saved in ChatbotRecord (SOW: all chatbot interactions are recorded), and the visitor's
# recent records are read back as conversation context below (slides, Production Considerations: "Store chatbot
# conversations on the server instead of locally")
@app.route('/api/chatbot', methods=['POST'])
def chatbotApi():
    data = request.get_json(silent=True) or {}  # the JSON the panel sent ({} if it was missing or not valid JSON)
    user_message = (data.get('message') or '').strip()[:500]  # the question, trimmed and limited to 500 characters
    # Conversation context read back from Chatbot Records (DFD: the Chatbot Accent Wall Record and Chatbot Merch Record
    # data flows from D4; CRUD matrix: the inquiry and response text are read back to keep conversation context)
    # The Flask session remembers which ChatbotRecord rows belong to this visitor's chat (the same way it remembers the
    # cart), and their saved questions and answers become the conversation the chatbot sees, so follow-up questions
    # like "how big is it?" still make sense
    # An empty chat in the browser means a new conversation (first visit, Clear chat, or End chat), so the list starts over
    if not data.get('history'):
        session['chatbot_record_ids'] = []
    history = []
    for each_id in session.get('chatbot_record_ids', []):
        past_record = ChatbotRecord.query.filter_by(chatbot_record_id=each_id).first()
        if past_record:
            history.append({'role': 'user', 'text': past_record.chatbot_record_inquiry_text})
            history.append({'role': 'assistant', 'text': past_record.chatbot_record_response_text})
    page_context = data.get('page_context') or {}

    # An empty message gets a short reminder instead of a call to Gemini
    if not user_message:
        return jsonify({'reply': 'Please type a question about our accent walls or store.'}), 400

    # Safety check: if the Gemini API key in the settings above is ever left empty, show a polite message instead of
    # calling Gemini and getting an error (not in the Module 12 sample; the key is above, so this rarely happens)
    if not app.config.get('GEMINI_API_KEY'):
        return jsonify({'reply': 'The chat assistant is not available right now. '
                                 'Please email us or request a quote, and Luka will get back to you.'}), 503

    try:
        reply, record_type, knowledge_id = generate_chatbot_reply(user_message, history, page_context)
    except Exception:
        app.logger.exception(
            'Chatbot error')  # writes the full error to the error log (PyCharm console or PythonAnywhere error log)
        return jsonify({'reply': 'Sorry, something went wrong on our end. Please try again in a moment.'}), 500

    # Link the conversation to the customer if a customer is logged in (visitors can chat without an account, so this may be None)
    customer_id = None
    if current_user.is_authenticated and current_user.role == 'CUSTOMER':
        customer = CustomerRecord.query.filter_by(customer_email=current_user.email).first()
        if customer:
            customer_id = customer.customer_id

    # Save the question and answer in ChatbotRecord (CRUD - CREATE); [:1000] keeps each within the column's 1000-character limit
    a_record = ChatbotRecord(chatbot_record_inquiry_text=user_message[:1000],
                             chatbot_record_response_text=reply[:1000],
                             chatbot_record_date=dt.now(),
                             chatbot_record_type=record_type,
                             customer_id=customer_id,
                             chatbot_knowledge_base_id=knowledge_id)
    db.session.add(a_record)
    db.session.commit()

    # Remember this record as part of the visitor's conversation, so the next question can read it back
    # (only the 4 newest records are kept, which is the last 8 messages the chatbot uses)
    session['chatbot_record_ids'] = (session.get('chatbot_record_ids', []) + [a_record.chatbot_record_id])[-4:]

    return jsonify({'reply': reply})


# ---------- Customer pages ----------


# Homepage
# CRUD - READ: the Featured Products cards are pulled from the MerchandiseInventoryRecord table, so they always match the store;
# only Active products with stock above 0 are featured (Discontinued products are hidden from customers, and sold-out ones can't be bought)
@app.route('/')
def index():
    # filter_by keeps only Active products, filter keeps only products with at least 1 in stock,
    # order_by sorts them by name, and limit(3) features at most 3 so the section stays one row on large screens
    featured_products = MerchandiseInventoryRecord.query.filter_by(merch_product_status='Active') \
        .filter(MerchandiseInventoryRecord.merch_stock_quantity > 0) \
        .order_by(MerchandiseInventoryRecord.merch_product_name) \
        .limit(3) \
        .all()
    # Average customer rating for the homepage, worked out from every saved CustomerReview (same math as the Reviews page):
    # total stars / number of reviews, rounded to one decimal; None when there are no reviews yet
    all_reviews = CustomerReview.query.all()
    review_count = len(all_reviews)
    average_rating = None
    if review_count > 0:
        total_stars = 0
        for each_review in all_reviews:
            total_stars = total_stars + each_review.customer_review_rating
        average_rating = round(total_stars / review_count, 1)
    return render_template('index.html', featured_products=featured_products,
                           average_rating=average_rating, review_count=review_count)


# About Lukelli Page
@app.route('/about')
def about():
    return render_template('about.html')


# Custom Accent Walls (Our Service)
# CRUD - READ (PricingRule): shows the base rate, the travel factor, and each material's and design pattern's price
# adjustment from the owner's Pricing Rules, so this page updates when the owner changes a rate (SOW 4.5.1)
@app.route('/accent-walls')
def accentWalls():
    # Base rate: the Dimension rule (e.g., $60.00 per square foot); .first() returns None if there is no Dimension rule
    base_rule = PricingRule.query.filter_by(pricing_rule_type='Dimension').first()

    # Material rules multiply the base rate (e.g., 1.10 = 10% more, 0.90 = 10% less), so each rate is shown as a short
    # phrase; stored by material name (e.g., material_adjustments['Black'] = '15% more on the base rate')
    material_adjustments = {}
    for each_rule in PricingRule.query.filter_by(pricing_rule_type='Material').all():
        percent_change = round((each_rule.pricing_rule_rate - 1) * 100)
        if percent_change > 0:
            material_adjustments[each_rule.pricing_rule_description] = f'{percent_change}% more on the base rate'
        elif percent_change < 0:
            # abs() drops the minus sign, since "less" already says the price goes down
            material_adjustments[each_rule.pricing_rule_description] = f'{abs(percent_change)}% less on the base rate'
        else:
            material_adjustments[each_rule.pricing_rule_description] = 'Included in base rate'

    # Detail rules: pattern rules add dollars per square foot, and the travel rule multiplies the price
    pattern_adjustments = {}
    travel_percent = None
    for each_rule in PricingRule.query.filter_by(pricing_rule_type='Detail').all():
        if each_rule.pricing_rule_description.startswith('Pattern - '):
            if each_rule.pricing_rule_rate > 0:
                adjustment = f'+${each_rule.pricing_rule_rate:.2f} per sq ft'
            else:
                adjustment = 'Included in base rate'
            # One rule can cover more than one pattern (e.g., "Pattern - Linear Fin / Waveform"), so each name gets the
            # same adjustment (same split as the quoteRequest route)
            for each_name in each_rule.pricing_rule_description.replace('Pattern - ', '', 1).split(' / '):
                pattern_adjustments[each_name] = adjustment
        elif each_rule.pricing_rule_description.startswith('Travel'):
            # e.g., 1.08 becomes 8 (shown as "adds 8%")
            travel_percent = round((each_rule.pricing_rule_rate - 1) * 100)

    return render_template('accent-walls.html', base_rule=base_rule, material_adjustments=material_adjustments,
                           pattern_adjustments=pattern_adjustments, travel_percent=travel_percent)


# Quote Request Step 1: load the choices customers can make and remember them for the next step
@app.route('/quote-request', methods=['GET', 'POST'])
def quoteRequest():
    # Load the available materials and designs from the saved price list (PricingRule table); their rates are used
    # for the preliminary estimate on the Review step (see calculate_estimate below)
    material_rules = PricingRule.query.filter_by(pricing_rule_type='Material') \
        .order_by(PricingRule.pricing_rule_id).all()
    detail_rules = PricingRule.query.filter_by(pricing_rule_type='Detail') \
        .order_by(PricingRule.pricing_rule_id).all()

    # The saved price list groups Linear Fin and Waveform under one entry, but customers choose between them separately on this page.
    # Match each listed choice to the example photo already used on the page (design photos come from the shared
    # PATTERN_PHOTOS list at the top of app.py, so the later quote request pages show the same photo for each design).
    material_photos = {
        'Natural Wood': '/static/images/materials/natural-wood.jpg',
        'Stained Wood': '/static/images/materials/stained-wood.jpg',
        'Black': '/static/images/materials/black.jpg',
        'White': '/static/images/materials/white.jpg',
        'Blue': '/static/images/materials/blue.jpg',
        'Custom': '/static/images/projects/custom-design-sketch.jpg'
    }
    material_options = []
    for each_rule in material_rules:
        material_options.append({'name': each_rule.pricing_rule_description,
                                 'photo': material_photos.get(each_rule.pricing_rule_description),
                                 'pricing_rule_id': each_rule.pricing_rule_id})

    pattern_options = []
    for each_rule in detail_rules:
        if each_rule.pricing_rule_description.startswith('Pattern - '):
            # One saved price entry can include several design names, so show each name as a separate choice for the customer.
            pattern_names = each_rule.pricing_rule_description.replace('Pattern - ', '', 1).split(' / ')
            for each_name in pattern_names:
                pattern_options.append({'name': each_name, 'photo': PATTERN_PHOTOS.get(each_name),
                                        'pricing_rule_id': each_rule.pricing_rule_id})

    selected_choices = session.get('quote_request', {})

    if request.method == 'POST':
        # Only accept a service type, design, and material that are currently offered on this page.
        service_type = request.form.get('service_type', '')
        design_pattern = request.form.get('design_pattern', '')
        material = request.form.get('material', '')
        valid_service_types = ['Residential', 'Commercial']
        valid_patterns = [each_option['name'] for each_option in pattern_options]
        valid_materials = [each_option['name'] for each_option in material_options]

        if (service_type not in valid_service_types or design_pattern not in valid_patterns
                or material not in valid_materials):
            flash('Choose a service type, design pattern, and material before continuing.', 'error')
            selected_choices = request.form
        else:
            # Remember the choices between quote pages and keep the numbers that identify their price entries,
            # so Review can work out the estimate and quoteSubmit can save which rules were used
            for each_option in pattern_options:
                if each_option['name'] == design_pattern:
                    pattern_rule_id = each_option['pricing_rule_id']
                    break
            for each_option in material_options:
                if each_option['name'] == material:
                    material_rule_id = each_option['pricing_rule_id']
                    break
            session['quote_request'] = {'service_type': service_type,
                                        'design_pattern': design_pattern,
                                        'material': material,
                                        'pattern_pricing_rule_id': pattern_rule_id,
                                        'material_pricing_rule_id': material_rule_id}
            return redirect(url_for('quoteDetails'))

    return render_template('quote-request/quote-request.html', material_options=material_options,
                           pattern_options=pattern_options, selected_choices=selected_choices)


# Quote Request Step 2: show saved choices and keep the wall details for the review step
@app.route('/quote-request/details', methods=['GET', 'POST'])
def quoteDetails():
    # Step 2 uses the choices made in Step 1. If the customer opens this page first,
    # send them to choose a service type, design, and material before entering wall details.
    quote_request = session.get('quote_request')
    if not quote_request:
        flash('Choose your project type, design, and material before entering wall details.', 'error')
        return redirect(url_for('quoteRequest'))

    form_values = {}

    if request.method == 'POST':
        # Keep the entered values so the page can refill the fields if anything needs correcting.
        form_values = request.form
        wall_width = request.form.get('wall_width', '').strip()
        wall_height = request.form.get('wall_height', '').strip()
        street_address = request.form.get('street_address', '').strip()
        city = request.form.get('city', '').strip()
        state = request.form.get('state', '').strip()
        zip_code = request.form.get('zip_code', '').strip()
        over_30_miles = request.form.get('over_30_miles', '')

        # Check that the measurements fit the limits shown on the page and that all required address fields are filled in.
        try:
            width_value = float(wall_width)
            height_value = float(wall_height)
            measurements_are_valid = 1 <= width_value <= 60 and 1 <= height_value <= 20
        except ValueError:
            measurements_are_valid = False

        address_is_complete = street_address and city and state and len(zip_code) == 5 and zip_code.isdigit()

        if not measurements_are_valid or not address_is_complete or over_30_miles not in ['Yes', 'No']:
            flash(
                'Enter valid wall measurements, a complete installation address, and the distance answer before continuing.',
                'error')
        else:
            # Save the measurements, address, and notes with the earlier choices so Review can show the complete request.
            quote_request.update({'wall_width': wall_width, 'wall_height': wall_height,
                                  'street_address': street_address, 'city': city, 'state': state,
                                  'zip_code': zip_code, 'over_30_miles': over_30_miles,
                                  'customization_notes': request.form.get('customization_notes', '').strip()})
            session['quote_request'] = quote_request
            return redirect(url_for('quoteReview'))

    # The chosen design's example photo (None if the design has no photo yet, so the page shows a general example instead)
    design_photo = PATTERN_PHOTOS.get(quote_request['design_pattern'])
    return render_template('quote-request/details.html', quote_request=quote_request, form_values=form_values,
                           design_pattern=quote_request['design_pattern'], design_photo=design_photo)


# Quote Request Step 3: show the saved project details before the customer submits the request
@app.route('/quote-request/review', methods=['GET', 'POST'])
def quoteReview():
    # Review needs the customer's choices and wall details. If something is missing, return them to the step they need to finish.
    quote_request = session.get('quote_request')
    if not quote_request:
        flash('Start your quote request by choosing a service type, design, and material.', 'error')
        return redirect(url_for('quoteRequest'))

    required_details = ['wall_width', 'wall_height', 'street_address', 'city', 'state', 'zip_code']
    for each_detail in required_details:
        if each_detail not in quote_request:
            flash('Enter your wall measurements and installation address before reviewing your request.', 'error')
            return redirect(url_for('quoteDetails'))

    # Prepare the wall size, address, and notes using the same display format as the confirmation page.
    wall_area, installation_address, customization_notes = summarize_quote_request(quote_request)

    # Look up the three pricing rules this request uses (base rate, material, and design pattern).
    # If the owner deleted one of them after the customer picked it, send the customer back to Step 1 to choose again
    base_rule, material_rule, pattern_rule = get_quote_request_rules(quote_request)
    if not base_rule or not material_rule or not pattern_rule:
        flash('One of your choices is no longer offered. Please choose your design and material again.', 'error')
        return redirect(url_for('quoteRequest'))

    # The preliminary estimate the customer sees before submitting (same math the owner sees on Pricing Rules)
    travel_rule = get_travel_rule(quote_request)
    estimate = calculate_estimate(wall_area, base_rule, material_rule, pattern_rule, travel_rule)

    # A signed-in customer already has an account, so the page shows their saved details instead of the contact
    # and password boxes; a guest gets the empty boxes (customer stays None for guests)
    customer = None
    if current_user.is_authenticated:
        customer = get_signed_in_customer()

    # If the last submit had a problem (like an email that already has an account), the page refills
    # the contact boxes with what the customer typed, so they don't have to type it all again
    form_values = session.get('quote_customer', {})

    return render_template('quote-request/review.html', quote_request=quote_request,
                           wall_area=wall_area, installation_address=installation_address,
                           customization_notes=customization_notes, estimate=estimate,
                           base_rule=base_rule, material_rule=material_rule, pattern_rule=pattern_rule,
                           travel_rule=travel_rule,
                           customer=customer, form_values=form_values)


# Quote Request Submit (/quote-request/submit): the Submit Quote Request button on Review sends the form here
# CRUD - CREATE: this is where a quote request finally gets saved to the database
#   1. find the customer (signed in) or make a new account for them (guest), the same way checkout does
#   2. save one QuoteRequest row with everything from Steps 1-3 and the preliminary estimate
#   3. save one QuoteAppliedPricingRule row for each rule used (base rate, material, and pattern),
#      so the quote keeps the rates from today even if the owner changes them later on Pricing Rules
#   4. clear the saved steps and open the confirmation page for the new quote number
@app.route('/quote-request/submit', methods=['POST'])
def quoteSubmit():
    # Same checks as Review: the customer must have finished Steps 1 and 2 before submitting
    quote_request = session.get('quote_request')
    if not quote_request:
        flash('Start your quote request by choosing a service type, design, and material.', 'error')
        return redirect(url_for('quoteRequest'))

    required_details = ['wall_width', 'wall_height', 'street_address', 'city', 'state', 'zip_code']
    for each_detail in required_details:
        if each_detail not in quote_request:
            flash('Enter your wall measurements and installation address before submitting your request.', 'error')
            return redirect(url_for('quoteDetails'))

    # Remember what the customer typed (but never the passwords), so Review can refill the boxes if something is wrong
    session['quote_customer'] = {'first_name': request.form.get('first_name', '').strip(),
                                 'last_name': request.form.get('last_name', '').strip(),
                                 'email': request.form.get('email', '').strip(),
                                 'phone': request.form.get('phone', '').strip(),
                                 'organization': request.form.get('organization', '').strip()}
    typed = session['quote_customer']

    # The "I understand this is a preliminary estimate" box is required on the page; this checks it again here
    if not request.form.get('estimate_acknowledgment'):
        flash('Please confirm that you understand the estimate is preliminary.', 'error')
        return redirect(url_for('quoteReview'))

    # The pricing rules for this request (if the owner deleted one, the customer has to choose again)
    base_rule, material_rule, pattern_rule = get_quote_request_rules(quote_request)
    if not base_rule or not material_rule or not pattern_rule:
        flash('One of your choices is no longer offered. Please choose your design and material again.', 'error')
        return redirect(url_for('quoteRequest'))

    # The full installation address on one line, e.g., 4410 Wisconsin Ave NW, Washington, DC 20016
    wall_area, installation_address, customization_notes = summarize_quote_request(quote_request)

    # ----- Step 1: who is this quote for? -----
    if current_user.is_authenticated:
        # Signed in: use their saved customer record (found by the email they signed in with)
        customer = get_signed_in_customer()
        if not customer:
            # The owner and employees have no CustomerRecord, so they can't submit a quote for themselves
            flash('Please sign in with a customer account to submit a quote request.', 'error')
            return redirect(url_for('quoteReview'))
        # Save any corrected name, phone, or address to their Customer Record (blank boxes keep what is saved);
        # the address is the installation address, the same one the guest path saves as the customer's address
        error = update_customer_details(customer, typed['first_name'], typed['last_name'], typed['phone'],
                                        installation_address)
        if error:
            flash(error, 'error')
            return redirect(url_for('quoteReview'))
    else:
        # Guest: make sure every contact box was filled in (the browser checks this too, but we check again)
        if not typed['first_name'] or not typed['last_name'] or not typed['email']:
            flash('Enter your name and email address before submitting.', 'error')
            return redirect(url_for('quoteReview'))

        # Phone must be exactly 10 numbers (same rule as the pattern on the page)
        if len(typed['phone']) != 10 or not typed['phone'].isdigit():
            flash('Enter a ten-digit phone number without spaces or punctuation.', 'error')
            return redirect(url_for('quoteReview'))

        # The two passwords have to match (same check as checkout)
        password = request.form.get('password', '')
        if not password or password != request.form.get('confirm_password', ''):
            flash('The passwords do not match. Please type them again.', 'error')
            return redirect(url_for('quoteReview'))

        # One account per email: if this email is already used, they should sign in instead
        if CustomerRecord.query.filter_by(customer_email=typed['email']).first() or \
                User.query.filter_by(email=typed['email']).first():
            flash('An account with this email already exists. Please sign in to submit your quote request.', 'error')
            return redirect(url_for('quoteReview'))

        # Save the phone like the other customers, e.g., (301) 555-0142
        phone = typed['phone']
        phone = f'({phone[0:3]}) {phone[3:6]}-{phone[6:]}'
        # Scramble the password so only the hash is saved (Module 10: Hashing Passwords)
        password_hash = generate_password_hash(password, method='pbkdf2:sha256')

        # CRUD - CREATE: the new customer's record and their login (their email is their username, same as checkout)
        # Their current address is the installation address they just typed
        customer = CustomerRecord(customer_f_name=typed['first_name'], customer_l_name=typed['last_name'],
                                  customer_email=typed['email'], customer_password_hash=password_hash,
                                  customer_address=installation_address, customer_phone=phone)
        db.session.add(customer)
        a_user = User(username=typed['email'], first_name=typed['first_name'], last_name=typed['last_name'],
                      email=typed['email'], password=password_hash, role='CUSTOMER')
        db.session.add(a_user)
        db.session.commit()  # saves the customer first, so customer.customer_id is ready for the quote below
        # Sign them in right away, so they can see their confirmation and My Quotes without signing in again
        login_user(a_user)

    # ----- Step 2: save the quote request -----
    # Wall size written like the sample quotes, e.g., 14 x 9 ft (126 sq ft)
    dimensions = f"{clean_number(quote_request['wall_width'])} x {clean_number(quote_request['wall_height'])} ft ({wall_area} sq ft)"

    # quote_details holds the rest of the request as "Label: value" parts separated by "; "
    # (the same format the Quote Portal and the owner's Quote Review already split into rows)
    # Any "; " the customer typed is changed to ", " so it doesn't break the parts apart
    details = f"Service type: {quote_request['service_type']}; Design pattern: {quote_request['design_pattern']}; " \
              f"Installation address: {installation_address}"
    details = details + f"; Over 30 miles from Bethesda: {quote_request.get('over_30_miles', 'No')}"
    if quote_request.get('customization_notes'):
        details = details + '; Customization notes: ' + quote_request['customization_notes'].replace('; ', ', ')
    if typed['organization']:  # optional, so it is only added when the customer typed one
        details = details + '; Organization: ' + typed['organization'].replace('; ', ', ')

    # The preliminary estimate from the pricing rules (the owner reviews it before anything is final)
    travel_rule = get_travel_rule(quote_request)
    # including the travel factor for sites more than 30 miles from Bethesda
    estimate = calculate_estimate(wall_area, base_rule, material_rule, pattern_rule, travel_rule)

    # CRUD - CREATE: QuoteRequest's __init__ starts every new quote as Pending Review with no approved amount yet
    quote = QuoteRequest(quote_request_date=dt.now(), quote_dimensions=dimensions,
                         quote_materials=quote_request['material'], quote_details=details,
                         quote_automated_estimate=estimate, customer_id=customer.customer_id)
    db.session.add(quote)
    db.session.commit()  # saves the quote first, so quote.quote_request_id (the quote number) is ready below

    # ----- Step 3: save which pricing rules made up the estimate -----
    # applied_pricing copies each rule's rate right now, so the quote's breakdown never changes later
    rules_used = [base_rule, material_rule, pattern_rule]
    if travel_rule:
        rules_used.append(travel_rule)
    for each_rule in rules_used:
        applied_rule = QuoteAppliedPricingRule(applied_pricing=each_rule.pricing_rule_rate,
                                               pricing_rule_id=each_rule.pricing_rule_id,
                                               quote_request_id=quote.quote_request_id)
        db.session.add(applied_rule)
    db.session.commit()

    # ----- Step 4: clean up and show the confirmation -----
    # The request is saved now, so forget the steps (a new request starts fresh)
    session.pop('quote_request', None)
    session.pop('quote_customer', None)
    # Request received email with a link to the new quote's Quote Portal (same helper as the payment receipts)
    portal_url = url_for('quotePortal', quote_request_id=quote.quote_request_id, _external=True)
    send_transaction_email(customer.customer_email,
                           f'Lukelli - Quote Request Q-{quote.quote_request_id} Received',
                           f'Thank you for your quote request. Luka will review it and follow up.\n\n'
                           f'Preliminary estimate: ${quote.quote_automated_estimate:,.2f}\n'
                           f'Track your quote: {portal_url}')
    # No flash message here: the confirmation page itself says the request was saved and shows the quote number
    return redirect(url_for('quoteConfirmation', quote_request_id=quote.quote_request_id))


# Quote Request Confirmation (/quote-request/confirmation/<quote_request_id>)
# CRUD - READ: shows the quote that was just saved, read back from the database (not from the session anymore),
# so the customer sees their real quote number, estimate, and the rules behind it
# Customer login required, and the quote must belong to the signed-in customer (same ownership check as the Quote Portal)
@app.route('/quote-request/confirmation/<int:quote_request_id>')
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def quoteConfirmation(quote_request_id):
    # Look up the quote by the number in the address (.first() gives None if there isn't one)
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()

    # Someone else's quote is treated the same as a quote that doesn't exist
    if quote and quote.customer_id != get_signed_in_customer().customer_id:
        quote = None

    if not quote:
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('quoteStatus'))

    customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
    details = split_quote_details(quote.quote_details)

    # Find the design saved with this quote (its "Design pattern" row) and that design's example photo
    # (design_photo stays None if the design has no photo yet, so the page shows a general example instead)
    design_pattern = ''
    for each_detail in details:
        if each_detail['label'] == 'Design pattern':
            design_pattern = each_detail['value']
    design_photo = PATTERN_PHOTOS.get(design_pattern)

    return render_template('quote-request/confirmation.html', quote=quote, customer=customer,
                           details=details,
                           applied_rules=get_applied_rules(quote_request_id),
                           steps=build_quote_steps(quote.quote_status),
                           status_class=quote_status_classes[quote.quote_status],
                           design_pattern=design_pattern, design_photo=design_photo)


# My Quotes (/quote-status): lists only the signed-in customer's quotes, newest first (CRUD - READ)
# (the Decline form on the Quote Decision page returns here)
@app.route('/quote-status', methods=['GET', 'POST'])
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def quoteStatus():
    # The signed-in customer's own record
    customer = get_signed_in_customer()
    # Only this customer's quotes (filter_by their customer_id), newest request first (.desc() = descending date)
    quotes = QuoteRequest.query.filter_by(customer_id=customer.customer_id) \
        .order_by(QuoteRequest.quote_request_date.desc()) \
        .all()
    # quote_status_classes gives each status its label color on the page (the same colors as the Quote Portal)
    return render_template('quote-status.html', quotes=quotes, quote_status_classes=quote_status_classes)


# ---------- Quote page helpers ----------
# Helper functions (snake_case, not routes) shared by My Quotes, the Quote Portal, Quote Decision, Deposit Confirmation,
# and the Quote Dashboard, so this code is written once and every page shows quotes the same way (DRY principle)

# Status label color for each quote status: a dictionary that pairs each status with its CSS class
# (e.g., quote_status_classes['Approved'] = 'status-approved'); colors set in style.css under .status-label
quote_status_classes = {'Pending Review': 'status-pending-review',
                        'Additional Information Required': 'status-info-required',
                        'Approved': 'status-approved', 'Accepted': 'status-accepted',
                        'Declined': 'status-declined', 'Paid': 'status-paid'}


# Builds the five-step quote tracker (Request Submitted, Pending Review, Approved, Accepted, Paid) shown on the Quote Portal,
# Quote Decision, and Deposit Confirmation pages; returns a list with one dictionary per step, e.g.,
# {'name': 'Approved', 'state': 'current', 'number': 3}, which the templates loop through to draw each step
def build_quote_steps(quote_status):
    # Where each status sits on the tracker (0 = Request Submitted ... 4 = Paid);
    # Additional Information Required sits at Pending Review, and Declined sits at Accepted
    status_positions = {'Pending Review': 1, 'Additional Information Required': 1, 'Approved': 2,
                        'Accepted': 3, 'Declined': 3, 'Paid': 4}
    current_position = status_positions[quote_status]

    steps = []
    step_names = ['Request Submitted', 'Pending Review', 'Approved', 'Accepted', 'Paid']
    # range(5) counts 0 to 4: steps before the quote's position are complete (all five once Paid), its own step is
    # current, and the rest are future
    for position in range(5):
        if position < current_position or quote_status == 'Paid':
            steps.append({'name': step_names[position], 'state': 'complete', 'number': position + 1})
        elif position == current_position:
            # The current step shows the quote's real status (e.g., Additional Information Required or Declined)
            steps.append({'name': quote_status, 'state': 'current', 'number': position + 1})
        else:
            steps.append({'name': step_names[position], 'state': 'future', 'number': position + 1})
    return steps


# Prepare the wall area, full installation address, and notes shown on both quote review pages.
# The area describes wall size rather than price, rounds to two decimal places, and omits .0 for whole numbers.
def summarize_quote_request(quote_request):
    wall_area = round(float(quote_request['wall_width']) * float(quote_request['wall_height']), 2)
    if wall_area.is_integer():
        wall_area = int(wall_area)

    installation_address = (f"{quote_request['street_address']}, {quote_request['city']}, "
                            f"{quote_request['state']} {quote_request['zip_code']}")
    customization_notes = quote_request.get('customization_notes') or 'None'

    return wall_area, installation_address, customization_notes


# Turns a typed measurement like "14.0" into 14 and "14.50" into 14.5, so wall sizes read cleanly (e.g., 14 x 9 ft)
def clean_number(value):
    number = float(value)
    if number.is_integer():
        return int(number)
    return number


# The pricing rules one quote request uses, looked up from the PricingRule table:
#   base_rule     = the Dimension rule (the base rate per square foot, $60.00 now)
#   material_rule = the material the customer picked in Step 1 (its multiplier, e.g., Black x 1.15)
#   pattern_rule  = the design pattern the customer picked in Step 1 (its extra rate per sq ft, e.g., Ripple + $6.00)
# Any of them is None if that rule was deleted after the customer picked it
def get_quote_request_rules(quote_request):
    base_rule = PricingRule.query.filter_by(pricing_rule_type='Dimension').first()
    material_rule = PricingRule.query.filter_by(pricing_rule_id=quote_request.get('material_pricing_rule_id')).first()
    pattern_rule = PricingRule.query.filter_by(pricing_rule_id=quote_request.get('pattern_pricing_rule_id')).first()
    return base_rule, material_rule, pattern_rule


# The Travel rule (x 1.08) when the customer answered Yes to "more than 30 miles from Bethesda"; otherwise None.
# It is the Detail rule whose description starts with "Travel", found the same way the Pricing Rules page finds it.
def get_travel_rule(quote_request):
    if quote_request.get('over_30_miles') != 'Yes':
        return None
    for each_rule in PricingRule.query.filter_by(pricing_rule_type='Detail').all():
        if each_rule.pricing_rule_description.startswith('Travel'):
            return each_rule
    return None


# Preliminary estimate math (the same formula shown on the owner's Pricing Rules page):
#   wall area x (base rate x material multiplier + pattern rate per sq ft)
#   e.g., 126 sq ft of Black Waveform = 126 x ($60.00 x 1.15 + $0.00) = $8,694.00
# travel_rule is the travel multiplier (x 1.08) and is only used when the customer answers that the site is more than
# 30 miles from Bethesda on Wall Details (get_travel_rule above); otherwise it is None and the estimate leaves it out
def calculate_estimate(wall_area, base_rule, material_rule, pattern_rule, travel_rule=None):
    estimate = wall_area * (base_rule.pricing_rule_rate * material_rule.pricing_rule_rate
                            + pattern_rule.pricing_rule_rate)
    if travel_rule:
        estimate = estimate * travel_rule.pricing_rule_rate
    return round(estimate, 2)  # round to cents


# Splits quote_details ("Label: value" parts separated by "; ", e.g., Service type: Commercial; Design pattern: Waveform)
# into a list of label and value pairs, so each part shows as its own row in the Request summary
def split_quote_details(quote_details):
    details = []
    for each_part in quote_details.split('; '):
        # split(': ', 1) splits only at the first ": ", so a value that has its own colon (e.g., an owner question) stays whole
        if ': ' in each_part:
            label, value = each_part.split(': ', 1)
            details.append({'label': label, 'value': value})
    return details


# Pricing rules applied to one quote, joined to PricingRule to get each rule's type and description (CRUD - READ)
# Same join and add_entity pattern as the Module 10 student_view_all route (students joined to their majors):
# .join links the two tables on pricing_rule_id, and .add_entity returns the PricingRule row alongside each match;
# each result is a pair: (the QuoteAppliedPricingRule row, its PricingRule row)
def get_applied_rules(quote_request_id):
    return QuoteAppliedPricingRule.query.filter_by(quote_request_id=quote_request_id) \
        .join(PricingRule, QuoteAppliedPricingRule.pricing_rule_id == PricingRule.pricing_rule_id) \
        .add_entity(PricingRule) \
        .all()


# Every quote joined to the customer who submitted it, newest first (same join and add_entity pattern as get_applied_rules);
# used by the Quote Dashboard; each result is a pair: (the QuoteRequest row, its CustomerRecord row)
def get_all_quotes():
    return QuoteRequest.query.join(CustomerRecord, QuoteRequest.customer_id == CustomerRecord.customer_id) \
        .add_entity(CustomerRecord) \
        .order_by(QuoteRequest.quote_request_date.desc()) \
        .all()


# Every deposit, stored by its quote number (e.g., deposits_by_quote[1049]) so a page can look up the deposit for each quote;
# used by the Quote Dashboard
def get_deposits_by_quote():
    deposits_by_quote = {}
    # Check newest deposit attempts first so the dashboard shows each quote's current attempt and keeps older attempts as history.
    for each_deposit in QuoteDeposit.query.order_by(QuoteDeposit.quote_deposit_id.desc()).all():
        deposits_by_quote.setdefault(each_deposit.quote_request_id, each_deposit)
    return deposits_by_quote


# Saves corrected contact details onto a signed-in customer's CustomerRecord (customerFName, customerLName, customerPhone,
# customerAddress), and onto the User row they sign in with, so the name in the navigation bar matches.
# A blank box keeps the saved value. Returns an error message if the phone is not ten digits, otherwise None.
# It does not commit; the route that calls it saves everything together with the order or quote.
def update_customer_details(customer, first_name, last_name, phone, address):
    # Keep only the digits, so "(301) 555-0142" and "3015550142" both work
    digits = ''.join(each_char for each_char in phone if each_char.isdigit())
    if phone and len(digits) != 10:
        return 'Enter a ten-digit phone number.'

    if first_name:
        customer.customer_f_name = first_name
        current_user.first_name = first_name
    if last_name:
        customer.customer_l_name = last_name
        current_user.last_name = last_name
    if phone:
        # Saved like the other customers, e.g., (301) 555-0142
        customer.customer_phone = f'({digits[0:3]}) {digits[3:6]}-{digits[6:]}'
    if address:
        customer.customer_address = address
    return None


# The CustomerRecord of the customer who is signed in, found by the email they log in with
# (current_user is the signed-in User row from Flask-Login; its email matches the customer's CustomerRecord email);
# every customer page uses this to check that a quote or order belongs to the person viewing it
def get_signed_in_customer():
    return CustomerRecord.query.filter_by(customer_email=current_user.email).first()


# Each order item joined to its product, so a page can show the product name beside the quantity and saved price;
# each result is a pair: (the MerchandiseOrderItem row, its MerchandiseInventoryRecord row)
def get_order_items(order_id):
    return MerchandiseOrderItem.query.filter_by(merchandise_order_id=order_id) \
        .join(MerchandiseInventoryRecord,
              MerchandiseOrderItem.merch_inventory_record_id == MerchandiseInventoryRecord.merch_inventory_record_id) \
        .add_entity(MerchandiseInventoryRecord) \
        .all()


# The most recent payment attempt is the one the customer can complete or retry; older declined attempts stay as history.
def get_latest_merchandise_payment(order_id):
    return MerchandisePayment.query.filter_by(merchandise_order_id=order_id) \
        .order_by(MerchandisePayment.merch_payment_id.desc()) \
        .first()


# The newest deposit attempt controls the customer's current PayPal button and the deposit status shown on their receipt.
def get_latest_quote_deposit(quote_request_id):
    return QuoteDeposit.query.filter_by(quote_request_id=quote_request_id) \
        .order_by(QuoteDeposit.quote_deposit_id.desc()) \
        .first()


# The browser sends a record number with the PayPal callback. This helper checks that the signed-in customer owns
# that order or quote before returning its newest payment attempt; it never returns another customer's record.
def get_customer_payment_attempt(payment_type, record_id):
    customer = get_signed_in_customer()
    if not customer:
        return None, None, None

    if payment_type == 'store':
        record = MerchandiseOrder.query.filter_by(merchandise_order_id=record_id).first()
        if record and record.customer_id == customer.customer_id:
            return record, get_latest_merchandise_payment(record_id), customer
    elif payment_type == 'deposit':
        record = QuoteRequest.query.filter_by(quote_request_id=record_id).first()
        if record and record.customer_id == customer.customer_id:
            return record, get_latest_quote_deposit(record_id), customer

    return None, None, None


# PayPal's browser button returns an order ID after the customer approves the purchase. This helper sends that ID
# and the server's sandbox credentials to PayPal to collect the money, then returns PayPal's response to Flask's
# capture route so the route can decide whether to mark the matching database attempt Approved or Declined.
def approve_payment(order_id):
    client_id = app.config.get('PAYPAL_CLIENT_ID')
    paypal_secret = app.config.get('PAYPAL_SECRET')
    if not client_id or not paypal_secret:
        raise ValueError('PayPal sandbox settings are missing from the environment variables.')

    # Capture the approved PayPal order. Do not stop on an unsuccessful HTTP response here: the route needs the
    # returned status so it can save a declined attempt and let the customer retry instead of showing an error page.
    response = requests.post(f"{app.config['PAYPAL_API']}/checkout/orders/{order_id}/capture",
                             auth=HTTPBasicAuth(client_id, paypal_secret),
                             json={})
    return response.json()


# Paid store orders, paid quote deposits, new quote requests, and the owner's quote updates use this function to send
# an email to the address saved on the customer's record. The with block closes the Gmail connection after sending.
# It returns False if settings are missing or Gmail fails; the saved payment or quote is not affected, and Flask writes
# the email problem to its log.
def send_transaction_email(recipient, subject, message):
    gmail_user = app.config.get('GMAIL_USER')
    gmail_password = app.config.get('GMAIL_APP_PASSWORD')
    if not gmail_user or not gmail_password:
        app.logger.error('Confirmation email was not sent because the local Gmail settings are missing.')
        return False

    try:
        with yagmail.SMTP(gmail_user, gmail_password) as yag:
            yag.send(recipient, subject, message)
    except Exception:
        app.logger.exception('Confirmation email could not be sent.')
        return False
    return True


# Quote update email for the Quote Review and Approval page (adminQuote): looks up the quote's customer and adds a
# link to that quote's Quote Portal, then sends it with send_transaction_email above
def send_quote_update_email(quote, subject, message):
    customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
    if not customer:
        return False
    portal_url = url_for('quotePortal', quote_request_id=quote.quote_request_id, _external=True)
    return send_transaction_email(customer.customer_email, subject, f'{message}\n\nView your quote: {portal_url}')


# After a failed or canceled attempt, send the customer to the existing store checkout or deposit receipt so they
# can see the saved record and start another payment attempt without submitting a new order or quote.
def get_payment_return_url(payment_type, record_id):
    if payment_type == 'store':
        return url_for('checkout')
    return url_for('depositConfirmation', quote_request_id=record_id)


# PayPal calls this route after the customer approves its button. payment_type tells Flask whether record_id is a
# store order or a quote request. The route checks ownership and the saved attempt, captures the payment, and only
# then updates the matching database records. Store orders also get a final stock check before PayPal is asked to charge.
@app.route('/payments/<string:payment_type>/<int:record_id>/capture', methods=['POST'])
@login_required
@role_required(['CUSTOMER'])
def capturePaypalOrder(payment_type, record_id):
    # Use the signed-in customer's account to find the requested order or quote and its newest Pending attempt.
    record, attempt, customer = get_customer_payment_attempt(payment_type, record_id)
    if not record or not attempt:
        return jsonify({'message': 'The payment could not be found.'}), 404

    # A refresh or repeated PayPal callback must not capture a completed payment or apply its changes twice.
    if payment_type == 'store' and record.merch_order_status == 'Payment Confirmed':
        return jsonify({'redirect_url': url_for('orderConfirmation',
                                                merchandise_order_id=record.merchandise_order_id)})
    if payment_type == 'deposit' and record.quote_status == 'Paid':
        return jsonify({'redirect_url': url_for('quotePortal', quote_request_id=record.quote_request_id)})
    if payment_type == 'deposit' and record.quote_status != 'Accepted':
        return jsonify({'message': 'This quote is not waiting for a deposit.'}), 409
    if payment_type == 'store' and record.merch_order_status != 'Order Received':
        return jsonify({'message': 'This order is not waiting for payment.'}), 409

    # The customer can pay only an order awaiting payment or an accepted quote, using its newest Pending attempt.
    # A Declined attempt stays in history and gets a new Pending row before another PayPal button is shown.
    attempt_status = attempt.payment_status if payment_type == 'store' else attempt.deposit_status
    if attempt_status != 'Pending':
        return jsonify({'message': 'This payment attempt is no longer available. Please return to checkout.'}), 409

    # onApprove sends PayPal's orderID as JSON. This ID connects the browser's approved checkout to this saved attempt.
    paypal_order_id = (request.get_json(silent=True) or {}).get('orderID')
    if not paypal_order_id:
        return jsonify({'message': 'PayPal did not provide a payment reference.'}), 400
    # Once a PayPal order has been connected to this attempt, reject a different PayPal order ID for the same attempt.
    if attempt.paypal_order_id and paypal_order_id != attempt.paypal_order_id:
        return jsonify({'message': 'This payment attempt is already linked to a different PayPal checkout.'}), 409

    store_items = []
    if payment_type == 'store':
        store_items = get_order_items(record.merchandise_order_id)
        # Check active status and quantity again immediately before capture: another customer may have bought these
        # products while this customer was reviewing the checkout. If so, do not ask PayPal to collect the money.
        for each_item, product in store_items:
            if product.merch_product_status != 'Active' or product.merch_stock_quantity < each_item.order_quantity:
                attempt.payment_status = 'Declined'
                db.session.commit()
                flash(
                    'An item is no longer available in the requested quantity. You were not charged; please review your cart.',
                    'error')
                return jsonify({'message': 'Inventory changed before payment. Please review your cart.',
                                'redirect_url': url_for('checkout')}), 409

    try:
        captured_payment = approve_payment(paypal_order_id)
    except (requests.RequestException, ValueError, KeyError):
        # A connection problem or missing PayPal setting means Flask could not confirm the result. Keep the order or
        # accepted quote, mark this attempt Declined, and let the customer create a fresh attempt to try again.
        app.logger.exception('PayPal could not complete the payment.')
        if payment_type == 'store':
            attempt.payment_status = 'Declined'
        else:
            attempt.deposit_status = 'Declined'
        attempt.paypal_order_id = paypal_order_id
        db.session.commit()
        return jsonify({'message': 'PayPal could not complete the payment. You can retry from this page.',
                        'redirect_url': get_payment_return_url(payment_type, record_id)}), 402

    # Only COMPLETED means PayPal collected the money. Other statuses leave the parent order or quote unpaid and
    # save this attempt as Declined so the customer can try again.
    if captured_payment.get('status') != 'COMPLETED':
        if payment_type == 'store':
            attempt.payment_status = 'Declined'
        else:
            attempt.deposit_status = 'Declined'
        attempt.paypal_order_id = paypal_order_id
        db.session.commit()
        flash('PayPal did not complete the payment. You can try again from this page.', 'error')
        return jsonify({'message': 'PayPal did not complete the payment.',
                        'redirect_url': get_payment_return_url(payment_type, record_id)}), 402

    # PayPal returns the actual charge inside purchase_units -> payments -> captures. Keep the capture ID for this
    # database attempt and read the charged amount so Flask can compare it with the amount saved before checkout.
    capture_id = None
    captured_amount = None
    for each_unit in captured_payment.get('purchase_units', []):
        captures = each_unit.get('payments', {}).get('captures', [])
        if captures:
            capture_id = captures[0].get('id')
            captured_amount = captures[0].get('amount', {}).get('value')
            break

    expected_amount = attempt.payment_amount if payment_type == 'store' else attempt.deposit_amount
    try:
        # Compare the amount PayPal reports with the saved order/deposit amount, not a value supplied by the browser.
        amount_matches = captured_amount is not None and round(float(captured_amount), 2) == round(expected_amount, 2)
    except (TypeError, ValueError):
        amount_matches = False

    if not amount_matches:
        # Save PayPal's references for staff to reconcile, but do not mark the order or quote paid when the amount
        # differs from the amount stored for this attempt.
        app.logger.error('PayPal captured an amount that did not match the saved payment attempt.')
        if payment_type == 'store':
            attempt.payment_status = 'Declined'
        else:
            attempt.deposit_status = 'Declined'
        attempt.paypal_order_id = paypal_order_id
        attempt.paypal_capture_id = capture_id
        db.session.commit()
        return jsonify({
            'message': 'PayPal completed a payment, but its amount did not match the saved total. Contact Lukelli before retrying.',
            'redirect_url': get_payment_return_url(payment_type, record_id)}), 409

    if payment_type == 'store':
        # Save the payment and order as successful together. A later callback sees these statuses above and returns
        # to the receipt without reducing stock again.
        attempt.payment_status = 'Approved'
        attempt.paypal_order_id = paypal_order_id
        attempt.paypal_capture_id = capture_id
        record.merch_order_status = 'Payment Confirmed'
        # CRUD - UPDATE: reduce the product stock now that PayPal has confirmed the purchase.
        for each_item, product in store_items:
            product.merch_stock_quantity = product.merch_stock_quantity - each_item.order_quantity
        db.session.commit()

        # Clear the cart only after PayPal confirms and the database has saved the approved payment, order, and stock change.
        session['cart'] = {}
        session.pop('pending_merchandise_order_id', None)
        item_lines = '\n'.join(
            f'{product.merch_product_name} x {each_item.order_quantity}: '
            f'${each_item.order_price * each_item.order_quantity:.2f}'
            for each_item, product in store_items)
        receipt_url = url_for('orderConfirmation', merchandise_order_id=record.merchandise_order_id,
                              _external=True)
        # Send the receipt only after the successful payment, order status, and stock change are saved.
        send_transaction_email(customer.customer_email,
                               f'Lukelli - Order M-{record.merchandise_order_id} Confirmed',
                               f'Your order payment is confirmed.\n\n{item_lines}\n\n'
                               f'Order total: ${attempt.payment_amount:.2f}\n'
                               f'View your receipt: {receipt_url}')
        return jsonify({'redirect_url': url_for('orderConfirmation',
                                                merchandise_order_id=record.merchandise_order_id)})

    # For deposits, keep the quote Accepted until PayPal confirms the payment. Then save this attempt as Approved
    # and change the quote to Paid, so the portal and receipt display the new status.
    attempt.deposit_status = 'Approved'
    attempt.paypal_order_id = paypal_order_id
    attempt.deposit_date = dt.now()
    attempt.paypal_capture_id = capture_id
    record.quote_status = 'Paid'
    db.session.commit()

    portal_url = url_for('quotePortal', quote_request_id=record.quote_request_id, _external=True)
    # Send the deposit receipt only after the saved quote and deposit both show successful payment.
    send_transaction_email(customer.customer_email,
                           f'Lukelli - Deposit Received for Q-{record.quote_request_id}',
                           f'Your deposit of ${attempt.deposit_amount:.2f} for quote Q-{record.quote_request_id} '
                           f'has been received.\n\nView your quote: {portal_url}')
    return jsonify({'redirect_url': url_for('depositConfirmation', quote_request_id=record.quote_request_id)})


# PayPal calls this route when the customer cancels its window or the button reports an error. Save the attempt as
# Declined, keep the store order or accepted quote available, and send the customer back with a message and retry path.
@app.route('/payments/<string:payment_type>/<int:record_id>/<string:result>', methods=['POST'])
@login_required
@role_required(['CUSTOMER'])
def paypalPaymentResult(payment_type, record_id, result):
    if result not in ['cancelled', 'failed']:
        return jsonify({'message': 'Unsupported payment result.'}), 400

    record, attempt, customer = get_customer_payment_attempt(payment_type, record_id)
    if not record or not attempt:
        return jsonify({'message': 'The payment could not be found.'}), 404

    # A delayed cancel/error callback can arrive after a successful capture. Preserve the successful status and receipt.
    if payment_type == 'store' and record.merch_order_status == 'Payment Confirmed':
        return jsonify({'redirect_url': url_for('orderConfirmation',
                                                merchandise_order_id=record.merchandise_order_id)})
    if payment_type == 'deposit' and record.quote_status == 'Paid':
        return jsonify({'redirect_url': url_for('depositConfirmation', quote_request_id=record.quote_request_id)})
    if payment_type == 'store' and attempt.payment_status == 'Approved':
        record.merch_order_status = 'Payment Confirmed'
        db.session.commit()
        return jsonify({'redirect_url': url_for('orderConfirmation',
                                                merchandise_order_id=record.merchandise_order_id)})
    if payment_type == 'deposit' and attempt.deposit_status == 'Approved':
        record.quote_status = 'Paid'
        db.session.commit()
        return jsonify({'redirect_url': url_for('depositConfirmation', quote_request_id=record.quote_request_id)})

    # Only a still-Pending attempt can become Declined. For a store order, keep its ID in the session so checkout
    # can reopen the same saved order; a quote remains Accepted so the customer can retry its deposit.
    attempt_status = attempt.payment_status if payment_type == 'store' else attempt.deposit_status
    if attempt_status == 'Pending':
        if payment_type == 'store':
            attempt.payment_status = 'Declined'
            session['pending_merchandise_order_id'] = record.merchandise_order_id
        else:
            attempt.deposit_status = 'Declined'
        db.session.commit()
    elif attempt_status == 'Approved':
        if payment_type == 'store':
            return jsonify({'redirect_url': url_for('orderConfirmation',
                                                    merchandise_order_id=record.merchandise_order_id)})
        return jsonify({'redirect_url': url_for('depositConfirmation', quote_request_id=record.quote_request_id)})
    else:
        return jsonify({'redirect_url': get_payment_return_url(payment_type, record_id)})

    if payment_type == 'store' and result == 'cancelled':
        flash('Payment was cancelled. Your order is saved and you can retry without placing it again.', 'error')
    elif payment_type == 'store':
        flash('PayPal could not complete the payment. Your order is saved and you can retry.', 'error')
    elif result == 'cancelled':
        flash('The deposit payment was cancelled. Your accepted quote is saved and you can retry.', 'error')
    else:
        flash('PayPal could not complete the deposit. Your accepted quote is saved and you can retry.', 'error')

    return jsonify({'redirect_url': get_payment_return_url(payment_type, record_id)})


# Quote Status Portal (/quote-portal/<quote_request_id>)
# Every View Quote link on My Quotes builds an address with that quote's number (e.g., /quote-portal/1049);
# <int:quote_request_id> takes the number from the address and passes it into this function,
# which looks up that one quote and sends it to quote-portal.html (CRUD - READ one quote)
# Customer login required, and the quote must belong to the signed-in customer: another customer's quote is treated
# as not found, so typing a different quote number never shows someone else's quote
@app.route('/quote-portal/<int:quote_request_id>')
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def quotePortal(quote_request_id):
    # Look up the quote whose number matches the address; .first() returns that quote, or None if no quote has that number
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()

    # Ownership check: if the quote's customer_id doesn't match the signed-in customer, the quote belongs to someone else,
    # so it is set to None and handled like a quote that doesn't exist (the else below shows "could not be found"),
    # which means typing another quote's number never shows someone else's quote or reveals that it exists
    if quote and quote.customer_id != get_signed_in_customer().customer_id:
        quote = None

    if quote:
        # The customer who submitted this quote (the CustomerRecord row linked by customer_id)
        customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
        return render_template('quote-portal.html', quote=quote, customer=customer,
                               applied_rules=get_applied_rules(quote_request_id),
                               status_class=quote_status_classes[quote.quote_status],
                               steps=build_quote_steps(quote.quote_status),
                               details=split_quote_details(quote.quote_details))
    else:
        # No quote has that number, or it belongs to another customer: send the customer back to My Quotes with a message
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('quoteStatus'))


# Quote Decision and Deposit (/quote-decision/<quote_request_id>)
# GET shows the approved quote; POST reads the hidden action field to tell which form was sent:
#   'accept'  = Accept and Pay Deposit (status becomes Accepted and a Pending deposit is created; CRUD - UPDATE and CREATE)
#   'decline' = Decline Quote from the confirmation popup (status becomes Declined; CRUD - UPDATE)
# Customer login required, and the quote must belong to the signed-in customer, so only the customer who
# requested the quote can view, accept, or decline it
@app.route('/quote-decision/<int:quote_request_id>', methods=['GET', 'POST'])
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def quoteDecision(quote_request_id):
    # Look up the quote by the quote number in the address (.first() returns None if no quote has that number)
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()

    # Ownership check: if the quote's customer_id doesn't match the signed-in customer, the quote belongs to someone else,
    # so it is set to None and handled like a quote that doesn't exist (the next check sends the customer to My Quotes);
    # this runs before both GET and POST, so a customer can never view, accept, or decline someone else's quote
    if quote and quote.customer_id != get_signed_in_customer().customer_id:
        quote = None

    # No quote has that number (or it belongs to another customer): send the customer back to My Quotes with a message
    if not quote:
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('quoteStatus'))

    # Only approved quotes can be accepted or declined (e.g., a quote that is already paid cannot be accepted again)
    if quote.quote_status != 'Approved':
        flash('This quote is not waiting for your decision.', 'error')
        return redirect(url_for('quotePortal', quote_request_id=quote_request_id))

    # GET: show the approved quote with the Accept and Decline buttons
    if request.method == 'GET':
        customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
        return render_template('quote-decision.html', quote=quote, customer=customer,
                               applied_rules=get_applied_rules(quote_request_id),
                               steps=build_quote_steps(quote.quote_status),
                               details=split_quote_details(quote.quote_details))

    # POST: the customer accepted or declined; the hidden action field says which form was sent
    elif request.method == 'POST':
        if request.form.get('action') == 'accept':
            # The "I agree" checkbox is required on the page; this checks it again in case the form was sent without it
            if not request.form.get('agree_terms'):
                flash('Please agree to the project terms before accepting your quote.', 'error')
                return redirect(url_for('quoteDecision', quote_request_id=quote_request_id))

            # CRUD - UPDATE: record the customer's decision in QuoteRequest
            quote.quote_status = 'Accepted'
            quote.quote_decision_date = dt.now()

            # CRUD - CREATE: a new QuoteDeposit for 30% of the owner's approved quote; it stays Pending until PayPal confirms payment
            deposit = QuoteDeposit(deposit_amount=quote.quote_approved_amount * 0.30, deposit_date=dt.now(),
                                   quote_request_id=quote_request_id)
            db.session.add(deposit)
            db.session.commit()
            return redirect(url_for('depositConfirmation', quote_request_id=quote_request_id))

        elif request.form.get('action') == 'decline':
            # CRUD - UPDATE: record the customer's decision in QuoteRequest
            quote.quote_status = 'Declined'
            quote.quote_decision_date = dt.now()
            db.session.commit()
            flash(f'Quote Q-{quote_request_id} was declined.', 'success')
            return redirect(url_for('quotePortal', quote_request_id=quote_request_id))

    # Defensive check: an unsupported request or form was sent, so return to the Quote Portal with a message
    flash('Invalid request. Please contact Lukelli if this problem persists.', 'error')
    return redirect(url_for('quotePortal', quote_request_id=quote_request_id))


# Deposit Payment Confirmation (/deposit-confirmation/<quote_request_id>)
# Opened after the customer accepts a quote (and again when PayPal returns them); shows the receipt from the QuoteRequest
# and QuoteDeposit rows, plus the PayPal button while the deposit is still Pending (CRUD - READ; SOW Process 1.5)
# Customer login required, and the quote must belong to the signed-in customer: another customer's quote is treated
# as having no deposit, so a customer can only ever see their own deposit receipts
@app.route('/deposit-confirmation/<int:quote_request_id>')
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def depositConfirmation(quote_request_id):
    # Look up the quote by the quote number in the address (.first() returns None if no quote has that number)
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()
    # The newest deposit attempt for this quote, so an old declined attempt never hides a later successful payment
    deposit = get_latest_quote_deposit(quote_request_id)

    # Ownership check: if the quote's customer_id doesn't match the signed-in customer, the quote belongs to someone else,
    # so it is set to None and handled like a quote with no deposit (the else below sends the customer to My Quotes
    # with a message), which means another customer's deposit receipt is never shown
    if quote and quote.customer_id != get_signed_in_customer().customer_id:
        quote = None

    # The receipt needs both the quote and its deposit
    if quote and deposit:
        # The customer who submitted this quote (for the greeting and the project summary)
        customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
        return render_template('deposit-confirmation.html', quote=quote, deposit=deposit, customer=customer,
                               steps=build_quote_steps(quote.quote_status),
                               details=split_quote_details(quote.quote_details),
                               paypal_client_id=app.config.get('PAYPAL_CLIENT_ID'))
    else:
        # No deposit yet (the quote was never accepted), or the quote belongs to another customer: back to My Quotes
        flash('No deposit was found for the quote you selected.', 'error')
        return redirect(url_for('quoteStatus'))


# A declined deposit stays in the database as history; this button creates a new attempt for the same Accepted quote.
@app.route('/quote-deposit/<int:quote_request_id>/retry', methods=['POST'])
@login_required
@role_required(['CUSTOMER'])
def retryQuoteDeposit(quote_request_id):
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()
    customer = get_signed_in_customer()
    if not quote or not customer or quote.customer_id != customer.customer_id:
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('quoteStatus'))

    latest_deposit = get_latest_quote_deposit(quote_request_id)
    if quote.quote_status != 'Accepted' or not latest_deposit or latest_deposit.deposit_status != 'Declined':
        flash('This quote is not ready for another deposit attempt.', 'error')
        return redirect(url_for('depositConfirmation', quote_request_id=quote_request_id))

    # A retry uses the same 30% of the approved quote as the first attempt, while keeping the declined attempt in history.
    retry_deposit = QuoteDeposit(deposit_amount=quote.quote_approved_amount * 0.30,
                                 deposit_date=dt.now(), quote_request_id=quote_request_id)
    db.session.add(retry_deposit)
    db.session.commit()
    return redirect(url_for('depositConfirmation', quote_request_id=quote_request_id))


# Clarification Response and Follow-up Inquiry (/quote-clarify/<quote_request_id>)
# The Reply, Send a Follow-up Inquiry, and Request an Adjustment buttons all open this page for one quote
# GET  = CRUD - READ: shows the quote, Lukelli's latest question (if there is one), and the reply form
# POST = CRUD - UPDATE: saves what the customer wrote onto their quote and sends it back to Lukelli for review
# Customer login required, and the quote must belong to the signed-in customer (same ownership check as the Quote Portal)
@app.route('/quote-clarify/<int:quote_request_id>', methods=['GET', 'POST'])
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def quoteClarify(quote_request_id):
    # Look up the quote by the number in the address (.first() gives None if there isn't one)
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()

    # Someone else's quote is treated the same as a quote that doesn't exist
    if quote and quote.customer_id != get_signed_in_customer().customer_id:
        quote = None

    if not quote:
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('quoteStatus'))

    # Paid quotes are finished, so there is nothing left to reply to (the portal hides the button too); declined quotes
    # can still send a follow-up, which returns them to Pending Review so Lukelli can review them again
    if quote.quote_status in ['Paid']:
        flash(f'Quote Q-{quote_request_id} is closed, so it can no longer be updated.', 'error')
        return redirect(url_for('quotePortal', quote_request_id=quote_request_id))

    # Split quote_details into rows, then find Lukelli's most recent question (the owner saves it on Quote Review
    # as an "Owner question" part); owner_question stays None if Lukelli never asked one
    details = split_quote_details(quote.quote_details)
    owner_question = None
    for each_detail in details:
        if each_detail['label'] == 'Owner question':
            owner_question = each_detail['value']  # keeps going, so the last (newest) question wins

    # The answer box is only required while Lukelli is waiting on an answer
    needs_answer = quote.quote_status == 'Additional Information Required'

    # Materials for the "change my material" dropdown come from the saved price list, same as the quote request page
    material_rules = PricingRule.query.filter_by(pricing_rule_type='Material').order_by(
        PricingRule.pricing_rule_id).all()
    material_names = []
    for each_rule in material_rules:
        material_names.append(each_rule.pricing_rule_description)

    if request.method == 'POST':
        # .strip() removes extra spaces, so a box with only spaces counts as empty
        response = request.form.get('clarification_response', '').strip()
        wall_width = request.form.get('wall_width', '').strip()
        wall_height = request.form.get('wall_height', '').strip()
        material = request.form.get('material', '').strip()
        inquiry_topic = request.form.get('inquiry_topic', '').strip()
        inquiry_message = request.form.get('inquiry_message', '').strip()

        # ----- Check what was sent -----
        error = None
        if needs_answer and not response:
            error = 'Please answer Lukelli\'s question before sending.'
        elif not response and not wall_width and not wall_height and not material and not inquiry_message:
            error = 'Add a change or a message before sending.'
        elif (wall_width or wall_height) and not (wall_width and wall_height):
            error = 'Enter both the new wall width and height, or leave both empty.'
        elif material and material not in material_names:
            error = 'Choose a material from the list.'

        # New measurements must be numbers inside the same limits as the quote request page (1-60 ft wide, 1-20 ft tall)
        if not error and wall_width:
            try:
                if not (1 <= float(wall_width) <= 60 and 1 <= float(wall_height) <= 20):
                    error = 'Wall width must be 1 to 60 ft and height 1 to 20 ft.'
            except ValueError:
                error = 'Enter the wall measurements as numbers.'

        if error:
            flash(error, 'error')
            return redirect(url_for('quoteClarify', quote_request_id=quote_request_id))

        # ----- Save it with the quote -----
        # Each piece is added to quote_details as one more "Label: value" part (same way the owner's question is saved),
        # so it shows up as its own row on the owner's Quote Review page and on the customer's Quote Portal.
        # The date goes in the label so the owner can tell when each reply came in.
        # Any "; " typed by the customer is changed to ", " so it doesn't break the parts apart
        today = dt.now().strftime('%b %d, %Y')
        if response:
            quote.quote_details = quote.quote_details + f'; Customer response ({today}): ' + response.replace('; ',
                                                                                                              ', ')
        if wall_width or material:
            # The customer is asking for a change; the owner decides whether to use it when they review the quote
            changes = []
            if wall_width:
                changes.append(f'wall size {clean_number(wall_width)} x {clean_number(wall_height)} ft')
            if material:
                changes.append(f'material {material}')
            quote.quote_details = quote.quote_details + f'; Requested change ({today}): ' + ' and '.join(changes)
        if inquiry_message:
            # Topic is optional, so "Other" is used when the customer didn't pick one
            topic = inquiry_topic or 'Other'
            quote.quote_details = quote.quote_details + f'; Follow-up inquiry - {topic} ({today}): ' + \
                                  inquiry_message.replace('; ', ', ')

        # ----- Recalculate the estimate when the customer changed the wall size or material -----
        # Accepted quotes are skipped: their deposit is already in progress, so the amount can't change under them;
        # for those, the change stays a note ("Requested change") for the owner, as before
        estimate_updated = False
        if (wall_width or material) and quote.quote_status in ['Pending Review', 'Additional Information Required',
                                                               'Approved', 'Declined']:
            # The quote's current rules, found by type: base rate, material, and design pattern
            base_rule = material_rule = pattern_rule = travel_rule = None
            for each_applied, each_rule in get_applied_rules(quote_request_id):
                if each_rule.pricing_rule_type == 'Dimension':
                    base_rule = each_rule
                elif each_rule.pricing_rule_type == 'Material':
                    material_rule = each_rule
                elif each_rule.pricing_rule_description.startswith('Pattern - '):
                    pattern_rule = each_rule
                elif each_rule.pricing_rule_description.startswith('Travel'):
                    travel_rule = each_rule

            # A new material replaces the old material rule
            if material:
                material_rule = PricingRule.query.filter_by(pricing_rule_type='Material',
                                                            pricing_rule_description=material).first()

            # Wall area: from the new size if one was sent, otherwise from the saved text like "14 x 9 ft (126 sq ft)"
            if wall_width:
                wall_area = round(float(wall_width) * float(wall_height), 2)
                if wall_area.is_integer():
                    wall_area = int(wall_area)
                new_dimensions = f"{clean_number(wall_width)} x {clean_number(wall_height)} ft ({wall_area} sq ft)"
            else:
                # Reads the square footage whether it's saved as "10 x 8 ft (80 sq ft)" or just "60 sq ft"
                area_match = re.search(r'([\d.]+) sq ft', quote.quote_dimensions)
                wall_area = float(area_match.group(1)) if area_match else None
                new_dimensions = quote.quote_dimensions

            if base_rule and material_rule and pattern_rule and wall_area:
                # CRUD - UPDATE: the quote's size, material, and estimate (same helper the quote request page uses)
                quote.quote_dimensions = new_dimensions
                quote.quote_materials = material_rule.pricing_rule_description
                quote.quote_automated_estimate = calculate_estimate(wall_area, base_rule, material_rule, pattern_rule,
                                                                    travel_rule)

                # CRUD - UPDATE: replace the saved breakdown with the new one (one row each for base, material, pattern)
                QuoteAppliedPricingRule.query.filter_by(quote_request_id=quote_request_id).delete()
                for each_rule in [base_rule, material_rule, pattern_rule] + ([travel_rule] if travel_rule else []):
                    db.session.add(QuoteAppliedPricingRule(applied_pricing=each_rule.pricing_rule_rate,
                                                           pricing_rule_id=each_rule.pricing_rule_id,
                                                           quote_request_id=quote_request_id))
                estimate_updated = True

        # ----- Send it back to Lukelli -----
        # Additional Information Required -> Pending Review: the customer answered, so the owner can review it again
        # Approved or Declined -> Pending Review: the old approved amount is cleared so the owner approves the new request
        # ("in" checks whether the status is one of the listed values; "==" compared it to the whole list and was never True)
        # Accepted stays Accepted: the deposit is already in progress, so the message is saved without undoing that
        if quote.quote_status in ['Additional Information Required', 'Approved', 'Declined']:
            if quote.quote_status in ['Approved', 'Declined']:
                quote.quote_approved_amount = None
            quote.quote_status = 'Pending Review'

        db.session.commit()  # saves the new details and status together
        if estimate_updated:
            flash(
                f'Your quote Q-{quote_request_id} was updated with a new estimate of ${quote.quote_automated_estimate:,.2f}. Lukelli will review it.',
                'success')
        else:
            flash(f'Your message about Quote Q-{quote_request_id} was sent to Lukelli.', 'success')
        return redirect(url_for('quotePortal', quote_request_id=quote_request_id))

    # Page opened normally (GET): show the form with this quote's real information
    return render_template('quote-clarify.html', quote=quote, details=details, owner_question=owner_question,
                           needs_answer=needs_answer, material_names=material_names,
                           status_class=quote_status_classes[quote.quote_status],
                           steps=build_quote_steps(quote.quote_status))


# Store Catalog (/store)
# Purpose: CRUD - READ (all products) for customers; shows every product saved in the MerchandiseInventoryRecord table,
# so any active product the owner adds or edits on Manage Products shows up here the same way (SOW: customers browse
# each product's name, type, price, and available stock quantity)
# How it works: the Product type filter form on store.html uses method="get", so the customer's choice is added to the
# web address (e.g., /store?product_type=Furniture); this route reads that choice, asks the database for the matching
# products, and sends them to store.html, which builds one product card per product
@app.route('/store')
def store():
    # Read the filter choice from the web address; request.args holds the values after the "?" in the address,
    # and .get() returns None when the store is opened without a filter (e.g., from the Store link in the navigation bar)
    product_type = request.args.get('product_type')

    if product_type:
        # A type was chosen: filter_by keeps only the products whose merch_product_type matches the choice,
        # order_by sorts them alphabetically by name, and .all() returns them as a list
        products = MerchandiseInventoryRecord.query.filter_by(merch_product_type=product_type,
                                                              merch_product_status='Active') \
            .order_by(MerchandiseInventoryRecord.merch_product_name).all()
    else:
        # If the customer did not choose a type, show every Active product and sort the names alphabetically.
        products = MerchandiseInventoryRecord.query.filter_by(merch_product_status='Active') \
            .order_by(MerchandiseInventoryRecord.merch_product_name).all()

    # Send the products to store.html for the product cards; product_type is sent too, so the dropdown
    # keeps showing the customer's choice after the page reloads
    return render_template('store.html', products=products, product_type=product_type)


# Product Details (/product/<id>)
# Purpose: CRUD - READ (one product) for customers; one template (product.html) shows whichever product was clicked
# How it works: every View Details link builds an address with that product's id (e.g., /product/2 for the Sound Diffusing Panel);
# <int:merch_inventory_record_id> takes the number from the address (whole numbers only) and passes it into this function,
# which looks up that one product and sends it to product.html
@app.route('/product/<int:merch_inventory_record_id>')
def productDetails(merch_inventory_record_id):
    # Look up the product whose id matches the number in the address; .first() returns that product, or None if no product has that id
    product = MerchandiseInventoryRecord.query.filter_by(merch_inventory_record_id=merch_inventory_record_id).first()

    if product and product.merch_product_status == 'Active':
        # Product found: show its page (product.html fills in the name, price, stock, details, and Add to Cart form from it)
        return render_template('product.html', product=product)
    else:
        # If this product number is not found, or the product has been discontinued, return the customer to the store with a message.
        flash('This product is no longer available in the store.', 'error')
        return redirect(url_for('store'))


# Shopping Cart (/cart)
# Purpose: shows the products the customer added, checks each quantity against the available stock, and totals the order;
# a quantity above the available stock is lowered to the stock with a message, so the cart never holds more than can be ordered
# Where the cart is kept: Flask's session, a small storage space tied to the customer's browser that is remembered from page to page
# (signed with the app's SECRET_KEY so it cannot be edited); session['cart'] holds each product's id and quantity, e.g. {'2': 1, '3': 2}
# Only the id and quantity are kept there; the name, price, photo, and stock are read from MerchandiseInventoryRecord every time
# the cart opens, so the cart always shows the owner's current price and stock
# GET = the customer opens the cart (e.g., clicks Cart in the navigation bar)
# POST = a form sends a change here; its hidden action field says which kind:
#   'add'    = Add to Cart on the product page (adds the quantity to what is already in the cart)
#   'update' = the quantity field on this page (sent automatically as soon as the customer changes it; replaces the quantity)
#   'remove' = the Remove button on this page (takes the product out of the cart)
@app.route('/cart', methods=['GET', 'POST'])
def cart():
    # Get the saved cart, or an empty cart ({}) if the customer has not added anything yet
    cart_contents = session.get('cart', {})

    if request.method == 'POST':
        # Which product and which kind of change the form sent
        product_id = request.form['merch_inventory_record_id']
        action = request.form['action']

        if action == 'remove':
            # Take the product out of the cart (only if it is in the cart)
            if product_id in cart_contents:
                del cart_contents[product_id]
        else:
            # Look up the product again because it may have been discontinued after the customer opened its page.
            product = MerchandiseInventoryRecord.query.filter_by(
                merch_inventory_record_id=product_id).first()
            if not product or product.merch_product_status != 'Active':
                cart_contents.pop(product_id, None)
                flash('This product is no longer available and was removed from your cart.', 'error')
                session['cart'] = cart_contents
                return redirect(url_for('cart'))

            # Add and update both send a quantity; isdigit() checks it is a whole number (it is False for an empty field or a minus sign)
            quantity = request.form['quantity']
            if quantity.isdigit():
                quantity = int(quantity)
                if action == 'add':
                    # Add to what is already in the cart (0 if the product is not in the cart yet)
                    quantity = cart_contents.get(product_id, 0) + quantity
                if quantity > 0:
                    cart_contents[product_id] = quantity
                elif product_id in cart_contents:
                    # A quantity of 0 removes the product, the same as clicking Remove
                    del cart_contents[product_id]
            else:
                flash('Please enter a quantity of 1 or more.', 'error')

        # Save the changed cart back into the session, then reload the cart page with a GET request
        # (redirecting after a POST stops the browser from re-sending the form if the customer refreshes the page;
        # the stock check below then runs on the new quantities)
        session['cart'] = cart_contents
        return redirect(url_for('cart'))

    # Build the rows for cart.html: one dictionary per product, with the product's database record, quantity, and line total
    cart_items = []
    subtotal = 0
    for product_id in list(cart_contents):
        product = MerchandiseInventoryRecord.query.filter_by(merch_inventory_record_id=product_id).first()

        if not product:
            # The owner removed this product from the store, so it is taken out of the cart too
            del cart_contents[product_id]
        elif product.merch_product_status != 'Active':
            # Remove a discontinued item from an older cart so the customer cannot order it after it leaves the store.
            del cart_contents[product_id]
            flash(f'{product.merch_product_name} is discontinued, so it was removed from your cart.', 'error')
        elif product.merch_stock_quantity == 0:
            # Sold out (e.g., the last one sold after the customer added it): the product is taken out of the cart with a message
            del cart_contents[product_id]
            flash(f'{product.merch_product_name} is sold out, so it was removed from your cart.', 'error')
        else:
            # Stock check: a quantity above the available stock is lowered to the stock, with a message explaining the change
            if cart_contents[product_id] > product.merch_stock_quantity:
                cart_contents[product_id] = product.merch_stock_quantity
                flash(f'Only {product.merch_stock_quantity} of the {product.merch_product_name} '
                      f'{"is" if product.merch_stock_quantity == 1 else "are"} in stock, so your quantity was changed to '
                      f'{product.merch_stock_quantity}.', 'error')
            quantity = cart_contents[product_id]
            line_total = product.merch_price * quantity  # line total = price x quantity
            subtotal = subtotal + line_total  # subtotal = every line total added together
            cart_items.append({'product': product, 'quantity': quantity, 'line_total': line_total})

    # Save any quantities the stock check changed or removed
    session['cart'] = cart_contents

    # Send the rows and subtotal to cart.html:
    #   cart_items -> {% for %} loop that builds one table row per product
    #   subtotal   -> Order Summary's Subtotal
    return render_template('cart.html', cart_items=cart_items, subtotal=subtotal)


# Customer Order Checkout (/checkout): checks the cart, creates a saved order with a Pending payment, and displays its PayPal button
# GET = the customer opens checkout (e.g., clicks Proceed to Checkout on the cart page)
# POST = the Place Order button sends the form here; stock is checked again because another customer may have bought
#        the same product since it was added to the cart. Stock is checked once more in the capture route before charging.
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    # Guests and customers only: the owner and employees can't place store orders, so they get Access Denied
    if current_user.is_authenticated and current_user.role in ['OWNER', 'EMPLOYEE']:
        return render_template('access_denied.html')

    # If Place Order already saved a pending order, keep this visit tied to it so a retry never creates a duplicate order.
    pending_order_id = session.get('pending_merchandise_order_id')
    if not pending_order_id and current_user.is_authenticated:
        customer = get_signed_in_customer()
        if customer:
            # If the browser session ended while PayPal was open, resume the customer's newest unpaid order from the database.
            pending_order = MerchandiseOrder.query.filter_by(customer_id=customer.customer_id,
                                                             merch_order_status='Order Received') \
                .order_by(MerchandiseOrder.merchandise_order_id.desc()) \
                .first()
            if pending_order:
                pending_order_id = pending_order.merchandise_order_id
                session['pending_merchandise_order_id'] = pending_order_id

    if pending_order_id:
        pending_order = MerchandiseOrder.query.filter_by(merchandise_order_id=pending_order_id).first()
        customer = get_signed_in_customer() if current_user.is_authenticated else None

        if not current_user.is_authenticated:
            flash('Sign in to continue the payment for your saved order.', 'error')
            return redirect(url_for('login', next=url_for('checkout')))
        if not pending_order or not customer or pending_order.customer_id != customer.customer_id:
            session.pop('pending_merchandise_order_id', None)
            flash('The saved order could not be found for this account. Please review your cart.', 'error')
            return redirect(url_for('cart'))
        if pending_order.merch_order_status == 'Payment Confirmed':
            session.pop('pending_merchandise_order_id', None)
            return redirect(url_for('orderConfirmation', merchandise_order_id=pending_order_id))

        saved_items = get_order_items(pending_order_id)
        # Do not send a customer to PayPal if stock changed while the saved order was waiting for payment.
        inventory_changed = not saved_items
        for each_item, product in saved_items:
            if (product.merch_product_status != 'Active'
                    or product.merch_stock_quantity < each_item.order_quantity):
                inventory_changed = True
        if inventory_changed:
            session.pop('pending_merchandise_order_id', None)
            flash('An item in the saved order is no longer available in that quantity. '
                  'You were not charged; please review your cart.', 'error')
            return redirect(url_for('cart'))

        order_items = [{'product': product, 'name': product.merch_product_name,
                        'quantity': each_item.order_quantity, 'price': each_item.order_price}
                       for each_item, product in saved_items]
        # Add each saved item's price times its quantity to get the order subtotal.
        subtotal = 0
        for item in order_items:
            subtotal = subtotal + item['price'] * item['quantity']
        shipping = SHIPPING_FEE
        tax = round(subtotal * TAX_RATE, 2)
        order_total = subtotal + shipping + tax
        payment = get_latest_merchandise_payment(pending_order_id)

        # Each declined attempt stays in the database; make the next Pending attempt for the same saved order.
        if not payment or payment.payment_status == 'Declined':
            payment = MerchandisePayment(payment_amount=order_total, payment_date=dt.now(),
                                         merchandise_order_id=pending_order_id)
            db.session.add(payment)
            db.session.commit()
        elif payment.payment_status == 'Approved':
            pending_order.merch_order_status = 'Payment Confirmed'
            db.session.commit()
            session.pop('pending_merchandise_order_id', None)
            return redirect(url_for('orderConfirmation', merchandise_order_id=pending_order_id))

        return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                               tax=tax, order_total=order_total, pending_order=pending_order,
                               payment=payment, paypal_client_id=app.config.get('PAYPAL_CLIENT_ID'))

    # Get the saved cart ({} if the customer has not added anything), the same session cart the cart route uses
    cart_contents = session.get('cart', {})
    # An empty cart has nothing to check out, so send the customer back to the cart with a message
    if not cart_contents:
        flash('Your cart is empty. Add a product before checking out.', 'error')
        return redirect(url_for('cart'))

    # Build the order review rows from the cart using each product's current database name and price. The flag is set
    # if any selected product is missing, discontinued, or has fewer available units than the customer requested.
    order_items = []
    stock_changed = False
    for product_id in cart_contents:
        product = MerchandiseInventoryRecord.query.filter_by(merch_inventory_record_id=product_id).first()
        if (not product or product.merch_product_status != 'Active'
                or product.merch_stock_quantity < cart_contents[product_id]):
            stock_changed = True
        else:
            order_items.append({'product': product, 'name': product.merch_product_name,
                                'quantity': cart_contents[product_id], 'price': product.merch_price})

    # Before showing checkout or saving an order, make sure every item is still available in the requested quantity.
    # If not, return to the cart, where discontinued items are removed and quantities above stock are lowered.
    if stock_changed:
        if request.method == 'POST':
            flash('An item in your cart is no longer available in that quantity, so your order was not placed '
                  'and you were not charged. Please review your cart.', 'error')
        else:
            flash(
                'An item in your cart is no longer available in that quantity. Please review your cart before checking out.',
                'error')
        return redirect(url_for('cart'))

    # Totals: add each item's price x quantity, then apply the shared shipping fee and tax rate.
    subtotal = 0
    for item in order_items:
        subtotal = subtotal + item['price'] * item['quantity']
    shipping = SHIPPING_FEE
    tax = round(subtotal * TAX_RATE, 2)
    order_total = subtotal + shipping + tax

    if request.method == 'POST':
        # the two passwords have to match (the browser already checked that every field is filled in and formatted right);
        # signed-in customers don't see the account box, so this only checks when a password was sent
        if 'password' in request.form and request.form['password'] != request.form['confirm_password']:
            return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                                   tax=tax, order_total=order_total,
                                   error='The passwords do not match. Please type them again.')

        # Shipping address from the form, written as one line (e.g., 4410 Wisconsin Ave NW, Washington, DC 20016);
        # .upper() makes the state capital letters
        address = f"{request.form['street_address']}, {request.form['city']}, {request.form['state'].upper()} {request.form['zip_code']}"

        if current_user.is_authenticated:
            # Find the signed-in customer's saved record using the shared helper.
            customer = get_signed_in_customer()
            if not customer:
                # The owner and employees have no CustomerRecord, so they can't place store orders
                return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                                       tax=tax, order_total=order_total,
                                       error='Please sign in with a customer account to place an order.')
            # Save any corrected name, phone, or address to the customer's record (the order keeps its own address copy below)
            error = update_customer_details(customer, request.form.get('first_name', '').strip(),
                                            request.form.get('last_name', '').strip(),
                                            request.form.get('phone', '').strip(), address)
            if error:
                return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                                       tax=tax, order_total=order_total, error=error)
        else:
            # Guest: an account is created with the email and password they entered, unless that email already has an account
            email = request.form['email']
            if CustomerRecord.query.filter_by(customer_email=email).first() or User.query.filter_by(
                    email=email).first():
                return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                                       tax=tax, order_total=order_total,
                                       error='An account with this email already exists. Please sign in to place your order.')

            # Phone is ten digits (checked by the form), saved in the same format as the other customers, e.g., (301) 555-0142
            phone = request.form['phone']
            phone = f'({phone[0:3]}) {phone[3:6]}-{phone[6:]}'
            # generate_password_hash scrambles the password so only the hash is saved (Module 10: Hashing Passwords)
            password_hash = generate_password_hash(request.form['password'], method='pbkdf2:sha256')

            # CRUD - CREATE: the CustomerRecord for the order, and a User so they can sign in later
            # (their email is their username, the same as the other customers in create_db.py)
            customer = CustomerRecord(customer_f_name=request.form['first_name'],
                                      customer_l_name=request.form['last_name'],
                                      customer_email=email, customer_password_hash=password_hash,
                                      customer_address=address, customer_phone=phone)
            db.session.add(customer)
            a_user = User(username=email, first_name=request.form['first_name'], last_name=request.form['last_name'],
                          email=email, password=password_hash, role='CUSTOMER')
            db.session.add(a_user)
            db.session.commit()  # saves the customer first, so customer.customer_id is ready for the order below
            # Sign the new customer in right away, so they can open their order confirmation and My Quotes
            # (both require a customer login) without signing in again
            login_user(a_user)

        # Save the order and its shipping-address snapshot before opening PayPal. The order starts as Order Received;
        # this preserves the request if payment is canceled and prevents a retry from creating a second order.
        order = MerchandiseOrder(merch_order_date=dt.now(), merch_shipping_address=address,
                                 customer_id=customer.customer_id)
        db.session.add(order)
        db.session.commit()  # saves the order first, so order.merchandise_order_id is ready for the items and payment below

        # Save one order item per product, including the price shown today. These saved prices keep the order total
        # stable if the store changes its prices later; inventory is reduced only after PayPal confirms payment.
        for item in order_items:
            order_item = MerchandiseOrderItem(order_quantity=item['quantity'], order_price=item['price'],
                                              merch_inventory_record_id=item['product'].merch_inventory_record_id,
                                              merchandise_order_id=order.merchandise_order_id)
            db.session.add(order_item)

        # Save a Pending payment tied to this order before showing the PayPal button. The capture route will change
        # its status after PayPal responds, while a failed attempt remains in the payment history.
        payment = MerchandisePayment(payment_amount=order_total, payment_date=dt.now(),
                                     merchandise_order_id=order.merchandise_order_id)
        db.session.add(payment)
        db.session.commit()  # saves the order items and Pending payment before the customer opens PayPal
        session['pending_merchandise_order_id'] = order.merchandise_order_id
        return redirect(url_for('checkout'))

    return render_template('checkout.html', order_items=order_items, subtotal=subtotal, shipping=shipping,
                           tax=tax, order_total=order_total)


# Order Confirmation (/order-confirmation/<merchandise_order_id>): PayPal sends the customer here after the server saves a completed capture
# <int:merchandise_order_id> takes the order number from the address; the route looks up that one order (CRUD - READ one order)
# Customer login required, and the order must belong to the signed-in customer: an order placed by someone else
# is treated as not found, so a customer can only ever see their own receipts
@app.route('/order-confirmation/<int:merchandise_order_id>')
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def orderConfirmation(merchandise_order_id):
    # Look up the order whose number matches the address (.first() returns None if no order has that number)
    order = MerchandiseOrder.query.filter_by(merchandise_order_id=merchandise_order_id).first()

    # Ownership check: compare the order's customer_id with the signed-in customer's customer_id;
    # if they don't match, the order belongs to someone else, so it is set to None and handled exactly like
    # an order that doesn't exist (the else below shows "could not be found"), which means typing another
    # order's number never shows someone else's receipt or even reveals that the order exists
    if order and order.customer_id != get_signed_in_customer().customer_id:
        order = None

    if order:
        # The customer, payment, and order items joined to their products for the receipt
        customer = CustomerRecord.query.filter_by(customer_id=order.customer_id).first()
        payment = get_latest_merchandise_payment(merchandise_order_id)
        items = get_order_items(merchandise_order_id)

        # A direct visit to an unpaid receipt returns the customer to the saved order's PayPal step.
        if order.merch_order_status != 'Payment Confirmed' or not payment or payment.payment_status != 'Approved':
            session['pending_merchandise_order_id'] = order.merchandise_order_id
            flash('Complete payment to view your order confirmation.', 'error')
            return redirect(url_for('checkout'))

        # Totals use the saved item prices and the same shared shipping fee and tax rate as checkout.
        subtotal = 0
        for each_item, each_product in items:
            subtotal = subtotal + each_item.order_price * each_item.order_quantity
        shipping = SHIPPING_FEE
        tax = round(subtotal * TAX_RATE, 2)

        return render_template('order-confirmation.html', order=order, customer=customer, payment=payment, items=items,
                               subtotal=subtotal, shipping=shipping, tax=tax)
    else:
        # No order has that number, or it belongs to another customer: send the customer to the store with a message
        flash('The order you selected could not be found.', 'error')
        return redirect(url_for('store'))


# Customer Review Submission (/customer-review)
# Login required: a signed-out visitor who clicks Leave a Review is sent to /login first
# Eligibility: a customer can review once Lukelli has their money for finished work, meaning they have
# a Paid accent wall quote or a Payment Confirmed merchandise order; anyone else is sent to My Quotes with a message
@app.route('/customer-review', methods=['GET', 'POST'])
@login_required  # not signed in -> sent to /login
@role_required(['CUSTOMER'])  # the owner and employees -> Access Denied page
def customerReview():
    # The signed-in customer's own record (found by the email they signed in with)
    customer = get_signed_in_customer()
    # Look for one of this customer's quotes that is Paid (the commas in filter_by mean "and":
    # the quote must belong to this customer AND be Paid); .first() returns None if there isn't one
    paid_quote = QuoteRequest.query.filter_by(customer_id=customer.customer_id, quote_status='Paid').first()
    # Look for one of this customer's store orders whose payment went through
    confirmed_order = MerchandiseOrder.query.filter_by(customer_id=customer.customer_id,
                                                       merch_order_status='Payment Confirmed').first()
    # Neither found: the customer has nothing to review yet, so send them to My Quotes with an explanation
    if not paid_quote and not confirmed_order:
        flash('You can leave a review once you have a paid accent wall project or a completed store order.', 'error')
        return redirect(url_for('quoteStatus'))

    # Submit Review (POST): save the review to the CustomerReview table
    if request.method == 'POST':
        # Read the values from the form (the name attributes in customer-review.html)
        review_type = request.form.get('review_type')
        rating = request.form.get('rating')
        # .strip() removes extra spaces, so a written review made of only spaces counts as blank
        review_text = request.form.get('review_text', '').strip()

        # Server-side checks (the form's required fields check these too, but the route checks again in case a form
        # is sent another way): a review type and a rating from 1 to 5 must be chosen
        if review_type not in ['Accent wall', 'Merchandise'] or rating not in ['1', '2', '3', '4', '5']:
            flash('Please choose what you are reviewing and a rating from 1 to 5.', 'error')
            return redirect(url_for('customerReview'))

        # The customer can only review what they bought: an accent wall needs a Paid quote, and merchandise needs
        # a Payment Confirmed order (found above)
        if review_type == 'Accent wall' and not paid_quote:
            flash('You can review an accent wall once your accent wall project is paid.', 'error')
            return redirect(url_for('customerReview'))
        if review_type == 'Merchandise' and not confirmed_order:
            flash('You can review our merchandise once you have a completed store order.', 'error')
            return redirect(url_for('customerReview'))

        # A blank written review is saved as None (empty), since the written review is optional
        if review_text == '':
            review_text = None

        # CRUD - CREATE: save the review (int() turns the rating text, e.g., '5', into the number 5)
        review = CustomerReview(customer_review_rating=int(rating), customer_review_date=dt.now(),
                                customer_review_type=review_type, customer_id=customer.customer_id,
                                customer_review_text=review_text)
        db.session.add(review)
        db.session.commit()

        # Thank the customer on the homepage (redirecting after a POST stops the review from being sent twice on refresh)
        flash('Thank you for your review!', 'success')
        return redirect(url_for('index'))

    # Eligible (GET): show the review form
    return render_template('customer-review.html')


# Sign In (/login): one shared login page for customers, the owner, and employees
# GET shows the sign-in form; POST checks the username and hashed password against the User table,
# logs the user in, and opens their page based on their role
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Read the values typed into the form (the name attributes from login.html)
        username = request.form.get('username')
        password = request.form.get('password')
        # The page the user was trying to open before being sent here (from the hidden redirect_route field; empty if none)
        redirect_route = request.form.get('redirect_route', '')

        # Find the user with that username in the User table (None if there isn't one)
        user = User.query.filter_by(username=username).first()

        # Check that the user exists and that the typed password matches the hashed password saved in the database
        if user and check_password_hash(user.password, password):
            login_user(user)  # Flask-Login remembers this user as logged in (current_user)

            # Return the user to the page they were trying to open (e.g., /customer-review); only addresses on this site
            # are allowed (they start with one "/"), so a link can never send the user to another website after signing in
            if redirect_route.startswith('/') and not redirect_route.startswith('//'):
                return redirect(redirect_route)

            # Otherwise open the same page each role landed on before: owner -> Quote Dashboard,
            # employee -> Quote Dashboard, customer -> My Quotes
            if current_user.role == 'OWNER':
                return redirect(url_for('adminQuotes'))
            elif current_user.role == 'EMPLOYEE':
                return redirect(url_for('adminQuotes'))
            elif current_user.role == 'CUSTOMER':
                return redirect(url_for('quoteStatus'))
        else:
            # Wrong username or password: the message shows on the sign-in card, and the page the user was trying
            # to open is kept in the address (next=...) so they still return there after signing in correctly
            flash('Your login information was not correct. Please try again.', 'error')
            if redirect_route:
                return redirect(url_for('login', next=redirect_route))

        return redirect(url_for('login'))

    # Page opened normally (GET) by someone who is already signed in: skip the form and open their page instead
    # (same check as the login route in the Module 11-13 TerpStore samples)
    if current_user.is_authenticated:
        if current_user.role == 'OWNER' or current_user.role == 'EMPLOYEE':
            return redirect(url_for('adminQuotes'))
        elif current_user.role == 'CUSTOMER':
            return redirect(url_for('quoteStatus'))

    # Page opened normally (GET): show the sign-in form; when @login_required sent the user here, Flask-Login adds the page
    # they were trying to open to the address (e.g., /login?next=/customer-review), so it is passed to the form as redirect_route
    return render_template('login.html', redirect_route=request.args.get('next', ''))


# Log Out (/logout): one shared log-out route for customers, the owner, and employees
@app.route('/logout')
@login_required  # only a signed-in user can log out; anyone else is sent to /login
def logout():
    logout_user()  # Flask-Login forgets the logged-in user
    return render_template('logout.html')


# ---------- Dashboard notification helpers ----------
# Shared by the Quote Dashboard, the Merchandise Orders page, and the sidebar badges on every staff page
# (written once here instead of repeating the same code in each route: DRY principle)

# Quote notifications, newest first; quotes and deposits_by_quote come from get_all_quotes and get_deposits_by_quote
def get_quote_notifications(quotes, deposits_by_quote):
    # Dashboard notifications: each one has the time it happened and stays until the owner addresses it
    #   Quote request submitted -> stays while the quote is Pending Review (goes away once the owner approves it or asks for clarification)
    #   Customer accepted / Deposit confirmed -> stays until the owner opens that quote after it happened
    #   (quote_owner_viewed_date is set by the adminQuote route each time the owner opens a quote)
    notifications = []
    for each_quote, each_customer in quotes:
        customer_name = each_customer.customer_f_name + ' ' + each_customer.customer_l_name
        viewed = each_quote.quote_owner_viewed_date
        if each_quote.quote_status == 'Pending Review':
            # Title is "Quote request submitted" (not "New quote request") so it doesn't read "New New ..." next to the New tag
            notifications.append({'title': 'Quote request submitted', 'quote_id': each_quote.quote_request_id,
                                  'customer': customer_name, 'amount': each_quote.quote_automated_estimate,
                                  'label': 'estimate', 'time': each_quote.quote_request_date, 'confirmed': False})
        if each_quote.quote_status == 'Accepted' and each_quote.quote_decision_date \
                and (viewed is None or viewed < each_quote.quote_decision_date):
            notifications.append({'title': 'Customer accepted quote', 'quote_id': each_quote.quote_request_id,
                                  'customer': customer_name, 'amount': each_quote.quote_approved_amount,
                                  'label': '', 'time': each_quote.quote_decision_date, 'confirmed': False})

        # Customer declined the quote: same rule as an accepted quote, so it shows until the owner
        # opens the quote after the decision was made (viewed is None means the owner hasn't opened it yet)
        if each_quote.quote_status == 'Declined' and each_quote.quote_decision_date \
                and (viewed is None or viewed < each_quote.quote_decision_date):
            notifications.append({'title': 'Customer declined quote', 'quote_id': each_quote.quote_request_id,
                                  'customer': customer_name, 'amount': each_quote.quote_approved_amount,
                                  'label': '', 'time': each_quote.quote_decision_date, 'confirmed': False})

        deposit = deposits_by_quote.get(each_quote.quote_request_id)
        if deposit and deposit.deposit_status == 'Approved' and (viewed is None or viewed < deposit.deposit_date):
            notifications.append({'title': 'Deposit payment confirmed', 'quote_id': each_quote.quote_request_id,
                                  'customer': customer_name, 'amount': deposit.deposit_amount,
                                  'label': 'deposit', 'time': deposit.deposit_date, 'confirmed': True})

    # Newest first: sort needs to know which value to compare, so the one-line lambda function gives it each
    # notification's time, and reverse=True puts the latest first
    notifications.sort(key=lambda each_note: each_note['time'], reverse=True)
    return notifications


# One row per merchandise order: a dictionary holding the order, its customer, its payment, and its items
def get_order_rows():
    order_rows = []
    for each_order, each_customer in get_all_orders():
        # The order's payment (None if the order has no payment yet)
        payment = get_latest_merchandise_payment(each_order.merchandise_order_id)
        # The order items are joined to their products so the report can show each product name
        items = get_order_items(each_order.merchandise_order_id)
        order_rows.append({'order': each_order, 'customer': each_customer, 'payment': payment, 'items': items})
    return order_rows


# Merchandise order notifications, newest first; order_rows comes from get_order_rows
def get_order_notifications(order_rows):
    # Dashboard notifications: each has the time it happened and stays until the owner opens that order
    #   Order placed          -> stays until the owner opens the order after it was placed
    #   Payment confirmed     -> stays until the owner opens the order after the payment was approved
    #   (merch_order_owner_viewed_date is set by the adminOrderDetails route each time the owner opens an order)
    notifications = []
    for each_row in order_rows:
        order = each_row['order']
        payment = each_row['payment']
        customer_name = each_row['customer'].customer_f_name + ' ' + each_row['customer'].customer_l_name
        viewed = order.merch_order_owner_viewed_date  # None if the owner has never opened this order
        # The order total comes from its payment; 0 if the order has no payment yet
        amount = 0
        if payment:
            amount = payment.payment_amount
        if viewed is None or viewed < order.merch_order_date:
            # Title is "Order placed" (not "New merchandise order") so it doesn't read "New New ..." next to the New tag
            notifications.append({'title': 'Order placed', 'order_id': order.merchandise_order_id,
                                  'customer': customer_name, 'amount': amount,
                                  'time': order.merch_order_date, 'confirmed': False})
        # 'confirmed': True gives a confirmed payment the green left border on the page
        if payment and payment.payment_status == 'Approved' and (viewed is None or viewed < payment.payment_date):
            notifications.append({'title': 'Payment confirmed', 'order_id': order.merchandise_order_id,
                                  'customer': customer_name, 'amount': amount,
                                  'time': payment.payment_date, 'confirmed': True})

    # Newest first (same sorting line as the quote notifications)
    notifications.sort(key=lambda each_note: each_note['time'], reverse=True)
    return notifications


# Sidebar badge counts: how many quote and order notifications are waiting for the owner, shown next to the Quotes and
# Orders links on every staff page (each staff route passes these to its template as badge_counts)
def get_badge_counts():
    quote_count = len(get_quote_notifications(get_all_quotes(), get_deposits_by_quote()))
    order_count = len(get_order_notifications(get_order_rows()))
    return {'quotes': quote_count, 'orders': order_count}


# ---------- Staff pages ----------

# Export CSV helper for the Quote Dashboard and Merchandise Orders reports
# to_csv (pandas) writes the DataFrame as CSV text; index=False leaves out pandas' row numbers
# The Content-Disposition header tells the browser to download the text as a .csv file named with today's date
def make_csv_download(df_report, file_name):
    csv_text = df_report.to_csv(index=False)
    file_name = file_name + '-' + dt.now().strftime('%Y-%m-%d') + '.csv'
    return csv_text, 200, {'Content-Type': 'text/csv',
                           'Content-Disposition': f'attachment; filename={file_name}'}


# Quote Dashboard and Status Report (where the owner lands after logging in)
# GET only (Flask's default): the page only displays quotes, and its filter form uses method="get"
# (CRUD - READ all quotes, same idea as student_view_all in the Module 9 Student Information System)
@app.route('/admin-quotes')
@login_required
@role_required(['OWNER', 'EMPLOYEE'])
def adminQuotes():
    # Every quote with its customer, newest first, and every deposit by quote number (helpers above)
    quotes = get_all_quotes()
    deposits_by_quote = get_deposits_by_quote()

    # Open Requests: quotes still waiting on the owner or the customer (Pending Review or Additional Information Required)
    open_count = 0
    # Quotes per status for the status row (starts every status at 0, e.g., {'Pending Review': 0, 'Approved': 0, ...})
    status_counts = {}
    for each_status in quote_status_classes:
        status_counts[each_status] = 0

    for each_quote, each_customer in quotes:
        status_counts[each_quote.quote_status] += 1
        if each_quote.quote_status == 'Pending Review' or each_quote.quote_status == 'Additional Information Required':
            open_count += 1

    # Deposits Collected: adds up every deposit PayPal approved
    deposits_collected = 0
    for each_deposit in deposits_by_quote.values():
        if each_deposit.deposit_status == 'Approved':
            deposits_collected += each_deposit.deposit_amount

    # ---------- Notifications box (same steps as the box on Merchandise Orders) ----------
    # Every unresolved notification, newest first (built by get_quote_notifications above); a notification stays
    # unresolved until the owner addresses it (see the rules in get_quote_notifications)
    notifications = get_quote_notifications(quotes, deposits_by_quote)
    unresolved_count = len(notifications)

    # "New" = it happened after this user last opened the box (quote_notifications_seen_date in the User table)
    seen_date = current_user.quote_notifications_seen_date  # None if they have never opened the box
    new_count = 0
    for each_note in notifications:
        each_note['is_new'] = seen_date is None or each_note['time'] > seen_date
        if each_note['is_new']:
            new_count = new_count + 1

    # View Notifications opens this page with ?notifications=open, which shows the list and saves that this user saw them
    show_notifications = request.args.get('notifications') == 'open'
    if show_notifications:
        current_user.quote_notifications_seen_date = dt.now()
        db.session.commit()
        new_count = 0

    # Box color: red = something new, yellow = seen but still unresolved, green = all caught up
    if new_count > 0:
        notification_state = 'new'
    elif unresolved_count > 0:
        notification_state = 'unresolved'
    else:
        notification_state = 'clear'

    # ---------- Quote Status Report filters ----------
    # The filter form uses method="get", so its choices arrive in the web address (e.g., /admin-quotes?status=Paid&period=2026-10)
    # and are read with request.args.get (the same way the Module 11-13 TerpStore samples read size_selection);
    # '' (empty) means that filter was not used
    search = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '')
    period = request.args.get('period', '')

    # Date filter options: one for each month that has quotes, newest first (strftime('%Y-%m') turns a date into
    # year-month text such as '2026-10', and '%b %Y' writes it out as 'Oct 2026')
    months = []
    month_values = []
    for each_quote, each_customer in quotes:
        month_value = each_quote.quote_request_date.strftime('%Y-%m')
        if month_value not in month_values:
            month_values.append(month_value)
            months.append({'value': month_value, 'label': each_quote.quote_request_date.strftime('%b %Y')})

    # Keep only the quotes that match every filter that was used (the summary figures, status counts, and notifications
    # above still count every quote; only the report table is filtered)
    report_quotes = []
    for each_quote, each_customer in quotes:
        matches = True
        if status_filter and each_quote.quote_status != status_filter:
            matches = False
        if period and each_quote.quote_request_date.strftime('%Y-%m') != period:
            matches = False
        # Search: the typed text can be part of the quote number (e.g., 1048 or Q-1048) or the customer's name;
        # .lower() makes the search ignore capital letters
        if search:
            quote_number = 'Q-' + str(each_quote.quote_request_id)
            customer_name = each_customer.customer_f_name + ' ' + each_customer.customer_l_name
            if search.lower() not in quote_number.lower() and search.lower() not in customer_name.lower():
                matches = False
        if matches:
            report_quotes.append((each_quote, each_customer))

    # Export CSV: the Export CSV button sends the same filters plus export=csv, so the file holds the rows in the table
    if request.args.get('export') == 'csv':
        report_data = []
        for each_quote, each_customer in report_quotes:
            # Deposit column matches the table, e.g., "$1,200.00 (Approved)", or "None" if the quote has no deposit
            deposit_text = 'None'
            if each_quote.quote_request_id in deposits_by_quote:
                each_deposit = deposits_by_quote[each_quote.quote_request_id]
                deposit_text = f'${each_deposit.deposit_amount:,.2f} ({each_deposit.deposit_status})'
            approved_text = ''
            if each_quote.quote_approved_amount:
                approved_text = f'${each_quote.quote_approved_amount:,.2f}'
            report_data.append(['Q-' + str(each_quote.quote_request_id),
                                each_quote.quote_request_date.strftime('%Y-%m-%d'),
                                each_customer.customer_f_name + ' ' + each_customer.customer_l_name,
                                f'${each_quote.quote_automated_estimate:,.2f}', approved_text,
                                each_quote.quote_status, deposit_text])
        # Rows go into a pandas DataFrame (Module 13), and to_csv turns the table into CSV text
        df_report = pd.DataFrame(report_data, columns=['Quote', 'Requested', 'Customer', 'Preliminary Estimate',
                                                       'Approved Amount', 'Status', 'Deposit'])
        return make_csv_download(df_report, 'quote-status-report')

    return render_template('admin-quotes.html', badge_counts=get_badge_counts(), quotes=quotes,
                           deposits_by_quote=deposits_by_quote,
                           open_count=open_count, status_counts=status_counts, deposits_collected=deposits_collected,
                           quote_status_classes=quote_status_classes, notifications=notifications,
                           unresolved_count=unresolved_count, new_count=new_count,
                           show_notifications=show_notifications, notification_state=notification_state,
                           report_quotes=report_quotes, today=dt.now(),
                           search=search, status_filter=status_filter, period=period, months=months)


# Quote Review and Approval
# The quote number in the web address (e.g., /admin-quote/1050) tells the page which quote was selected;
# <int:quote_request_id> only accepts whole numbers and passes the number into this function
# GET shows the quote (CRUD - READ one quote); POST is the Approve Quote or Request Clarification button on this page
@app.route('/admin-quote/<int:quote_request_id>', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER', 'EMPLOYEE'])
def adminQuote(quote_request_id):
    if request.method == 'POST':
        # Only the owner can approve a quote or request clarification; employees have read-only access,
        # so a form sent by an employee changes nothing and shows a message instead
        if current_user.role != 'OWNER':
            flash('You do not have permission to make changes.', 'error')
            return redirect(url_for('adminQuote', quote_request_id=quote_request_id))

        # Look up the quote whose number matches the address (.first() returns None if no quote has that number)
        quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()
        if not quote:
            flash('The quote you selected could not be found.', 'error')
            return redirect(url_for('adminQuotes'))

        # The owner can only act while the quote is in review; after that, the status follows the customer's decision
        # and the deposit payment (System Design Report), so a form sent later changes nothing
        if quote.quote_status not in ['Pending Review', 'Additional Information Required']:
            flash(f'Quote Q-{quote_request_id} is no longer in review, so its status cannot be changed here.', 'error')

        # CRUD - UPDATE (approve): the hidden action field in admin-quote.html says which form was sent
        elif request.form.get('action') == 'approve':
            # float() turns the typed amount into a number; try/except catches text that is not a number,
            # and the amount must be above $0 (the form's min="0.01" checks this too, but the route checks again)
            try:
                approved_amount = float(request.form.get('approved_amount', ''))
            except ValueError:
                approved_amount = 0
            if approved_amount > 0:
                # Save the owner's amount in quote_approved_amount; quote_automated_estimate is never changed,
                # so the original estimate can still be compared with the approved amount
                quote.quote_approved_amount = round(approved_amount, 2)
                quote.quote_status = 'Approved'
                db.session.commit()
                # Email the customer that the quote is ready to accept or decline on their Quote Portal
                send_quote_update_email(quote, f'Lukelli - Quote Q-{quote_request_id} Approved',
                                        f'Your quote Q-{quote_request_id} has been approved for '
                                        f'${quote.quote_approved_amount:,.2f}. Please review it and accept or '
                                        f'decline on your Quote Portal.')
                flash(f'Quote Q-{quote_request_id} was approved for ${quote.quote_approved_amount:,.2f}.', 'success')
            else:
                flash('Enter an approved amount greater than $0.', 'error')

        # CRUD - UPDATE (request clarification)
        elif request.form.get('action') == 'clarify':
            # .strip() removes extra spaces, so a question made of only spaces counts as blank
            question = request.form.get('question', '').strip()
            if question:
                # Save the question with the quote in quote_details as one more "Label: value" part, so it shows as an
                # "Owner question" row in the Request summary on both this page and the customer's Quote Portal;
                # "; " separates the parts, so any "; " typed in the question is changed to ", " to keep the parts apart
                quote.quote_details = quote.quote_details + '; Owner question: ' + question.replace('; ', ', ')
                quote.quote_status = 'Additional Information Required'
                db.session.commit()
                # Email the owner's question so a customer who is not on the site knows to reply on their Quote Portal
                send_quote_update_email(quote, f'Lukelli - More Information Needed for Q-{quote_request_id}',
                                        f'Luka has a question about your quote Q-{quote_request_id}:\n\n'
                                        f'{question}\n\nPlease reply on your Quote Portal.')
                flash(f'A clarification request for Quote Q-{quote_request_id} was sent to the customer.', 'success')
            else:
                flash('Enter a question for the customer before requesting clarification.', 'error')

        # Defensive check: neither form's action value was sent, so the request did not come from this page
        else:
            flash('Something went wrong. Please try again.', 'error')

        # Reload the same quote (redirecting after a POST stops the browser from re-sending the form on refresh)
        return redirect(url_for('adminQuote', quote_request_id=quote_request_id))

    # Page opened normally (GET): look up the quote whose number matches the address
    # (.first() returns that quote, or None if no quote has that number; same as the quotePortal route)
    quote = QuoteRequest.query.filter_by(quote_request_id=quote_request_id).first()

    if quote:
        # Save when the owner opened this quote, so its "Customer accepted", "Customer declined", and "Deposit confirmed"
        # notifications on the Quote Dashboard count as addressed; only the owner's visit counts, so an employee
        # viewing the quote does not clear the owner's notifications
        if current_user.role == 'OWNER':
            quote.quote_owner_viewed_date = dt.now()  # the current date and time
            db.session.commit()

        # The customer who submitted this quote (the CustomerRecord row linked by customer_id)
        customer = CustomerRecord.query.filter_by(customer_id=quote.customer_id).first()
        # Send the quote to admin-quote.html, using the shared quote helpers above for the status label color,
        # the five-step tracker, the Project Specifications rows, and the pricing rules applied to this quote
        return render_template('admin-quote.html', badge_counts=get_badge_counts(), quote=quote, customer=customer,
                               status_class=quote_status_classes[quote.quote_status],
                               steps=build_quote_steps(quote.quote_status),
                               details=split_quote_details(quote.quote_details),
                               applied_rules=get_applied_rules(quote_request_id))
    else:
        # No quote has that number (e.g., the address was typed wrong): send the owner back to the Quote Dashboard with a message
        flash('The quote you selected could not be found.', 'error')
        return redirect(url_for('adminQuotes'))


# Every merchandise order with its customer, newest first (same join and add_entity pattern as get_all_quotes);
# join connects each order to the customer it belongs to, and add_entity returns both rows together,
# so each result is a pair: (the MerchandiseOrder row, its CustomerRecord row)
def get_all_orders():
    return MerchandiseOrder.query.join(CustomerRecord, MerchandiseOrder.customer_id == CustomerRecord.customer_id) \
        .add_entity(CustomerRecord) \
        .order_by(MerchandiseOrder.merch_order_date.desc()) \
        .all()


# Merchandise Orders and Status Report (/admin-orders)
# Reads every order with its customer, payment, and items from the database (CRUD - READ), works out this month's
# figures, and builds the dashboard notifications for new orders and confirmed payments
@app.route('/admin-orders')
@login_required  # not signed in -> sent to /login
@role_required(['OWNER', 'EMPLOYEE'])  # customers -> Access Denied page
def adminOrders():
    # One row per order for the Merchandise Status Report: a dictionary holding the order, its customer,
    # its payment, and its items, so the page can show everything about the order in one table row
    order_rows = get_order_rows()

    # Monthly figures: how many orders were placed this month, and the sales from this month's Payment Confirmed orders
    # (strftime('%Y-%m') turns a date into year-month text such as '2026-11', so two dates in the same month match)
    this_month = dt.now().strftime('%Y-%m')
    orders_this_month = 0
    sales_this_month = 0
    for each_row in order_rows:
        if each_row['order'].merch_order_date.strftime('%Y-%m') == this_month:
            orders_this_month = orders_this_month + 1
            if each_row['order'].merch_order_status == 'Payment Confirmed' and each_row['payment']:
                sales_this_month = sales_this_month + each_row['payment'].payment_amount

    # Orders per status for the "Orders by Status" card (same idea as Quotes by Status on the Quote Dashboard):
    # starts both statuses at 0, then adds 1 for each order; order_status_classes gives each status its label color
    order_status_classes = {'Order Received': 'status-order-received', 'Payment Confirmed': 'status-payment-confirmed'}
    order_status_counts = {'Order Received': 0, 'Payment Confirmed': 0}
    for each_row in order_rows:
        if each_row['order'].merch_order_status in order_status_counts:
            order_status_counts[each_row['order'].merch_order_status] += 1

    # ---------- Notifications box ----------
    # Every unresolved notification, newest first (built by get_order_notifications above). The rules don't change:
    # a notification stays unresolved until the owner opens that order on Order Details
    notifications = get_order_notifications(order_rows)
    unresolved_count = len(notifications)

    # "New" = it happened after this user last opened the Notifications box (order_notifications_seen_date in the User table)
    # each_note['is_new'] lets the list put a New tag on those, and new_count is the number shown on the box
    seen_date = current_user.order_notifications_seen_date  # None if they have never opened the box
    new_count = 0
    for each_note in notifications:
        each_note['is_new'] = seen_date is None or each_note['time'] > seen_date
        if each_note['is_new']:
            new_count = new_count + 1

    # View Notifications opens this page with ?notifications=open in the address, which shows the list
    show_notifications = request.args.get('notifications') == 'open'
    if show_notifications:
        # Save that this user has now seen them, so next time the box says "unresolved" instead of "new"
        # (the New tags still show this one time, so they can tell which ones just came in)
        current_user.order_notifications_seen_date = dt.now()
        db.session.commit()
        new_count = 0

    # Which color the box gets (classes set in style.css under "Notifications box"):
    #   red    = something new came in since they last looked
    #   yellow = nothing new, but some are still unresolved (they've seen them but haven't opened those orders yet)
    #   green  = all caught up
    if new_count > 0:
        notification_state = 'new'
    elif unresolved_count > 0:
        notification_state = 'unresolved'
    else:
        notification_state = 'clear'

    # ---------- Merchandise Status Report filters (same steps as the Quote Dashboard's filters) ----------
    # The filter form uses method="get", so its choices arrive in the web address and are read with request.args.get;
    # '' (empty) means that filter was not used
    order_search = request.args.get('order_id', '').strip()
    status_filter = request.args.get('status', '')
    period = request.args.get('period', '')

    # Date filter options: one for each month that has orders, newest first (e.g., value '2026-09', label 'Sep 2026')
    months = []
    month_values = []
    for each_row in order_rows:
        month_value = each_row['order'].merch_order_date.strftime('%Y-%m')
        if month_value not in month_values:
            month_values.append(month_value)
            months.append({'value': month_value, 'label': each_row['order'].merch_order_date.strftime('%b %Y')})

    # Keep only the orders that match every filter that was used (the monthly figures and notifications above
    # still count every order; only the report table is filtered)
    report_rows = []
    for each_row in order_rows:
        matches = True
        if status_filter and each_row['order'].merch_order_status != status_filter:
            matches = False
        if period and each_row['order'].merch_order_date.strftime('%Y-%m') != period:
            matches = False
        # Order ID search: the typed text can be part of the order number (e.g., 2087 or M-2087); .lower() ignores capital letters
        if order_search and order_search.lower() not in ('M-' + str(each_row['order'].merchandise_order_id)).lower():
            matches = False
        if matches:
            report_rows.append(each_row)

    # Export CSV: same steps as the Quote Dashboard's export, using the filtered rows in the table
    if request.args.get('export') == 'csv':
        report_data = []
        for each_row in report_rows:
            # Items column lists each product with its quantity, e.g., "Mirror x 1; Shelf x 2"
            item_list = []
            for each_item, each_product in each_row['items']:
                item_list.append(f'{each_product.merch_product_name} x {each_item.order_quantity}')
            total_text = ''
            payment_text = 'None'
            if each_row['payment']:
                total_text = f"${each_row['payment'].payment_amount:,.2f}"
                payment_text = each_row['payment'].payment_status
            report_data.append(['M-' + str(each_row['order'].merchandise_order_id),
                                each_row['order'].merch_order_date.strftime('%Y-%m-%d'),
                                each_row['customer'].customer_f_name + ' ' + each_row['customer'].customer_l_name,
                                '; '.join(item_list), total_text, payment_text,
                                each_row['order'].merch_order_status])
        df_report = pd.DataFrame(report_data, columns=['Order', 'Date', 'Customer', 'Items', 'Total', 'Payment',
                                                       'Order Status'])
        return make_csv_download(df_report, 'merchandise-status-report')

    # month_label is the month's name for the figures (e.g., 'November 2026'); today is shown in the page heading
    return render_template('admin-orders.html', badge_counts=get_badge_counts(), order_rows=order_rows,
                           orders_this_month=orders_this_month,
                           sales_this_month=sales_this_month, month_label=dt.now().strftime('%B %Y'),
                           today=dt.now(), notifications=notifications, unresolved_count=unresolved_count,
                           new_count=new_count, show_notifications=show_notifications,
                           notification_state=notification_state, order_status_classes=order_status_classes,
                           order_status_counts=order_status_counts,
                           report_rows=report_rows, order_search=order_search, status_filter=status_filter,
                           period=period, months=months)


# Order Details (/admin-order-details/<merchandise_order_id>)
# The order number in the web address (e.g., /admin-order-details/2087) tells the page which order was selected;
# GET shows the order (CRUD - READ one order); POST is the owner's Save Changes button for correcting the order status
@app.route('/admin-order-details/<int:merchandise_order_id>', methods=['GET', 'POST'])
@login_required  # not signed in -> sent to /login
@role_required(['OWNER', 'EMPLOYEE'])  # customers -> Access Denied page
def adminOrderDetails(merchandise_order_id):
    # Look up the order whose number matches the address (.first() returns None if no order has that number)
    order = MerchandiseOrder.query.filter_by(merchandise_order_id=merchandise_order_id).first()
    if not order:
        # No order has that number (e.g., the address was typed wrong): back to Merchandise Orders with a message
        flash('The order you selected could not be found.', 'error')
        return redirect(url_for('adminOrders'))

    # The order's payment decides which status is allowed, so a manual change can never contradict the payment record
    payment = get_latest_merchandise_payment(merchandise_order_id)

    # Save Changes was clicked: check the chosen status against the user's role and the payment before saving it
    if request.method == 'POST':
        new_status = request.form['order_status']  # the status chosen in the dropdown
        # Only the owner can change an order's status (employees have read-only access)
        if current_user.role != 'OWNER':
            flash('You do not have permission to make changes.', 'error')
        # Payment Confirmed is only allowed when the payment is Approved
        elif new_status == 'Payment Confirmed' and (not payment or payment.payment_status != 'Approved'):
            flash('An order can only be Payment Confirmed once its payment is Approved.', 'error')
        # Order Received is only allowed while the payment is not Approved
        elif new_status == 'Order Received' and payment and payment.payment_status == 'Approved':
            flash("This order's payment is Approved, so its status stays Payment Confirmed.", 'error')
        # The status matches the payment and is one of the two allowed statuses
        elif new_status in ['Order Received', 'Payment Confirmed']:
            # CRUD - UPDATE: save the corrected status to the MerchandiseOrder table
            order.merch_order_status = new_status
            db.session.commit()
            flash(f'Order M-{merchandise_order_id} status was updated.', 'success')
        # Reload the same order, so refreshing the page doesn't send the form again
        return redirect(url_for('adminOrderDetails', merchandise_order_id=merchandise_order_id))

    # Page opened normally (GET): record when the owner opened this order, so its notifications count as read;
    # only the owner's visit counts, so an employee viewing the order does not clear the owner's notifications
    if current_user.role == 'OWNER':
        order.merch_order_owner_viewed_date = dt.now()  # the current date and time
        db.session.commit()

    # The customer who placed the order (the CustomerRecord row linked by customer_id)
    customer = CustomerRecord.query.filter_by(customer_id=order.customer_id).first()
    # The order items are joined to their products so the page can show each name and photo beside its saved price
    items = get_order_items(merchandise_order_id)

    return render_template('admin-order-details.html', badge_counts=get_badge_counts(), order=order, customer=customer,
                           payment=payment, items=items)


# Manage Products: show the full inventory to staff; the row forms let an Owner update stock or choose whether customers can buy each product.
@app.route('/manage-products', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER', 'EMPLOYEE'])
def manageProducts():
    # The Save buttons send either a new stock count or a new store status to this route.
    if request.method == 'POST':
        # Only Owners can update product stock and return message if it is not Owner credentials
        if current_user.role != 'OWNER':
            flash('You do not have permission to make changes.', 'error')
            return redirect(url_for('manageProducts'))

        # Find the product using the hidden id from the form
        product = MerchandiseInventoryRecord.query.filter_by(
            merch_inventory_record_id=request.form['merch_inventory_record_id']).first()
        if product:
            # CRUD - UPDATE (store status): runs when the store status form's Save button is clicked (its hidden action field is 'update_status')
            if request.form.get('action') == 'update_status':
                # This controls whether the product appears in the customer store; it leaves the stock count and past orders unchanged.
                new_status = request.form['merch_product_status']
                if new_status in ['Active', 'Discontinued']:
                    product.merch_product_status = new_status
                    db.session.commit()
                    flash(f'Store status for {product.merch_product_name} was updated.', 'success')
                else:
                    flash('Choose Active or Discontinued for the product status.', 'error')
            # CRUD - UPDATE (stock): runs when the stock form's Save button is clicked (its hidden action field is 'update_stock')
            elif request.form.get('action') == 'update_stock':
                # Stock is the number available now. Setting it to zero marks the product Sold out without discontinuing it.
                new_stock = request.form['merch_stock_quantity']
                # isdigit() is True only for a whole number of 0 or more, so a blank, negative, or decimal value is rejected here
                # even if the browser's min="0" and step="1" checks were skipped
                if new_stock.isdigit():
                    # int() turns the form's text into a whole number before it is saved to merch_stock_quantity
                    product.merch_stock_quantity = int(new_stock)
                    db.session.commit()
                    flash(f'Stock for {product.merch_product_name} was updated.', 'success')
                else:
                    flash('Enter a stock quantity of 0 or more.', 'error')
            # Defensive check: neither Save button's action value was sent, so the request did not come from this page;
            # nothing is changed and the owner is shown a message instead
            else:
                flash('Invalid request. Please contact support if this problem persists.', 'error')
        else:
            flash('Product could not be found.', 'error')
        return redirect(url_for('manageProducts'))

    # CRUD - READ: get every product from the database (sorted by name) and send them to the page
    products = MerchandiseInventoryRecord.query.order_by(MerchandiseInventoryRecord.merch_product_name).all()

    # Units Sold: start every product at 0, stored by its product number (e.g., units_sold[2] for the Sound Diffusing Panel)
    units_sold = {}
    for each_product in products:
        units_sold[each_product.merch_inventory_record_id] = 0

    # Every order line item whose order is Payment Confirmed (an unpaid order is not a sale yet);
    # .join links each MerchandiseOrderItem to its MerchandiseOrder so the order's status can be checked
    sold_items = MerchandiseOrderItem.query.join(MerchandiseOrder,
                                                 MerchandiseOrderItem.merchandise_order_id == MerchandiseOrder.merchandise_order_id) \
        .filter(MerchandiseOrder.merch_order_status == 'Payment Confirmed') \
        .all()

    # Add each line item's quantity to its product's total (e.g., 2 panels on one order + 2 on another = 4 sold)
    for each_item in sold_items:
        units_sold[each_item.merch_inventory_record_id] += each_item.order_quantity

    return render_template('manage-products.html', badge_counts=get_badge_counts(), products=products,
                           units_sold=units_sold)


# Server-side check for the Add/Edit Product form, shared by addProduct and editProduct: the form's required, min, and step
# settings stop bad values in the browser, but the route checks again in case those checks are skipped.
# Returns a message to show the owner, or None when the name, type, price, and stock are all valid
def product_form_error(form):
    # .strip() removes extra spaces, so a name or type made of only spaces counts as blank
    if not form.get('merch_product_name', '').strip() or not form.get('merch_product_type', '').strip():
        return 'Enter a product name and product type.'
    # float() turns the typed price into a number; try/except catches text that is not a number
    try:
        price = float(form.get('merch_price', ''))
    except ValueError:
        price = 0
    if price <= 0:
        return 'Enter a price greater than $0.'
    # isdigit() is True only for a whole number of 0 or more
    if not form.get('merch_stock_quantity', '').isdigit():
        return 'Enter a stock quantity of 0 or more.'
    return None


# Add Product (GET shows an empty form; POST saves the new product)
@app.route('/edit-product', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER'])
def addProduct():
    # CRUD - CREATE: runs when Save Product is clicked on the empty form
    if request.method == 'POST':
        # Stop and show the form again with a message if a required value is missing or invalid (nothing is saved)
        error = product_form_error(request.form)
        if error:
            flash(error, 'error')
            return render_template('edit-product.html', badge_counts=get_badge_counts())

        # save the photo first, but only if one was picked
        photo = request.files['merch_product_photo']
        photo_filename = ''
        if photo.filename != '':
            photo_filename = secure_filename(photo.filename)
            photo.save(os.path.join(product_photo_folder,
                                    photo_filename))  # saves the photo into that folder under its cleaned file name

        # make the new product from what was typed in the form
        product = MerchandiseInventoryRecord(merch_product_name=request.form['merch_product_name'],
                                             merch_product_type=request.form['merch_product_type'],
                                             merch_stock_quantity=request.form['merch_stock_quantity'],
                                             merch_price=request.form['merch_price'],
                                             merch_product_description=request.form['merch_product_description'],
                                             merch_product_dimensions=request.form['merch_product_dimensions'],
                                             merch_product_materials=request.form['merch_product_materials'],
                                             merch_product_photo=photo_filename)
        # add it and save it to the database
        db.session.add(product)
        db.session.commit()
        flash(f'{product.merch_product_name} was added.', 'success')
        return redirect(url_for('manageProducts'))

    # clicking + Add Product just shows the empty form
    return render_template('edit-product.html', badge_counts=get_badge_counts())


# Edit Product (GET shows the form filled in with the product; POST saves the changes)
@app.route('/edit-product/<int:merch_inventory_record_id>', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER'])
def editProduct(merch_inventory_record_id):
    # CRUD - READ (one product): look up the product using the id in the address
    product = MerchandiseInventoryRecord.query.filter_by(merch_inventory_record_id=merch_inventory_record_id).first()
    if not product:
        flash('Product could not be found.', 'error')
        return redirect(url_for('manageProducts'))

    # CRUD - UPDATE: runs when Save Product is clicked on the Edit form
    if request.method == 'POST':
        # Stop and show the form again with a message if a required value is missing or invalid (nothing is changed)
        error = product_form_error(request.form)
        if error:
            flash(error, 'error')
            return render_template('edit-product.html', badge_counts=get_badge_counts(), product=product)

        # swap the old values for what was typed in the form
        product.merch_product_name = request.form['merch_product_name']
        product.merch_product_type = request.form['merch_product_type']
        product.merch_stock_quantity = request.form['merch_stock_quantity']
        product.merch_price = request.form['merch_price']
        product.merch_product_description = request.form['merch_product_description']
        product.merch_product_dimensions = request.form['merch_product_dimensions']
        product.merch_product_materials = request.form['merch_product_materials']

        # Only replace the photo if a new one was uploaded
        photo = request.files['merch_product_photo']
        if photo.filename != '':
            product.merch_product_photo = secure_filename(photo.filename)
            photo.save(os.path.join(product_photo_folder,
                                    product.merch_product_photo))  # saves the new photo into that folder under its cleaned file name

        # save the changes (no add() needed since the product is already in the database)
        db.session.commit()
        flash(f'{product.merch_product_name} was updated.', 'success')
        return redirect(url_for('manageProducts'))

    # clicking Edit shows the form filled in with this product
    return render_template('edit-product.html', badge_counts=get_badge_counts(), product=product)


# Delete Product (the Remove Product button in the popup on Manage Products sends here)
@app.route('/delete-product/<int:merch_inventory_record_id>', methods=['POST'])
@login_required
@role_required(['OWNER'])
def deleteProduct(merch_inventory_record_id):
    # CRUD - DELETE: find the product using the id in the address
    product = MerchandiseInventoryRecord.query.filter_by(merch_inventory_record_id=merch_inventory_record_id).first()
    # Check whether the product appears on any past order (MerchandiseOrderItem points to it with a foreign key)
    order_item = MerchandiseOrderItem.query.filter_by(merch_inventory_record_id=merch_inventory_record_id).first()
    if product and order_item:
        # Keep products that appear on past orders so those orders still identify what was bought; mark one Discontinued to hide it from the store.
        flash(
            f'{product.merch_product_name} appears on past orders and cannot be deleted. Mark it Discontinued instead.',
            'error')
    elif product:
        # delete it and save the change
        db.session.delete(product)
        db.session.commit()
        flash(f'{product.merch_product_name} was removed.', 'removed')
    else:
        flash('Product could not be found.', 'error')
    return redirect(url_for('manageProducts'))


# Pricing Rules (/pricing-rules): the owner's price list that every automated estimate uses (PricingRule table)
# CRUD - READ:   the Rules by type table lists every rule (Dimension first, then Material, then Detail)
# CRUD - CREATE: the Add a rule form (action = 'add')
# CRUD - UPDATE: Edit opens the same form filled in with that rule (?edit=<id> in the address), then saves (action = 'update')
# CRUD - DELETE: handled by deletePricingRule below
# The Estimate check form uses method="get", so it never changes anything; it just runs the estimate math with the current rates
# Owner only: employees and customers get the Access Denied page
@app.route('/pricing-rules', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER'])
def pricingRules():
    # The three kinds of rules, in the order they show on the page
    rule_types = ['Dimension', 'Material', 'Detail']

    if request.method == 'POST':
        action = request.form.get('action')
        rule_type = request.form.get('rule_type', '')
        description = request.form.get('description', '').strip()

        # float() turns the typed rate into a number; text that isn't a number becomes -1 so the check below catches it
        try:
            rate = float(request.form.get('rate', ''))
        except ValueError:
            rate = -1

        # When editing, look up the rule being changed (None when adding a new one)
        rule = None
        if action == 'update':
            rule = PricingRule.query.filter_by(pricing_rule_id=request.form.get('pricing_rule_id')).first()
            if not rule:
                flash('The rule you selected could not be found.', 'error')
                return redirect(url_for('pricingRules'))

        # Another rule with the same description? (descriptions are how the quote request page tells rules apart)
        same_name = PricingRule.query.filter_by(pricing_rule_description=description).first()
        # The one Dimension (base rate) rule, if there is one: used by the check below
        existing_base = PricingRule.query.filter_by(pricing_rule_type='Dimension').first()

        # ----- Check the form -----
        error = None
        if rule_type not in rule_types:
            error = 'Choose a rule type.'
        elif not description or len(description) > 100:
            error = 'Enter a description (up to 100 characters).'
        elif rate < 0:
            error = 'Enter a rate of 0 or more, as a number.'
        elif rule_type == 'Material' and rate == 0:
            error = 'A material rate multiplies the price, so it has to be more than 0.'
        elif same_name and same_name != rule:
            error = f'There is already a rule called "{description}".'
        elif rule_type == 'Dimension' and existing_base and existing_base != rule:
            # The estimate uses one base rate per square foot, so there can only be one Dimension rule
            # (this covers adding one and changing another rule's type to Dimension; editing the base rate itself is fine)
            error = 'There can only be one base rate. Edit the existing Dimension rule instead.'
        elif rule and rule.pricing_rule_type == 'Dimension' and rule_type != 'Dimension':
            # Every estimate needs the base rate (it also can't be deleted), so it can't be turned into another type
            error = 'The base rate is used by every estimate, so its type cannot change. Edit its rate instead.'
        if error:
            flash(error, 'error')
            if rule:
                return redirect(url_for('pricingRules', edit=rule.pricing_rule_id))
            return redirect(url_for('pricingRules'))

        if action == 'add':
            # CRUD - CREATE: save the new rule; a new Material shows up on the quote request page right away,
            # and so does a new Detail rule whose description starts with "Pattern - "
            new_rule = PricingRule(pricing_rule_type=rule_type, pricing_rule_description=description,
                                   pricing_rule_rate=round(rate, 2))
            db.session.add(new_rule)
            db.session.commit()
            flash(f'{description} was added.', 'success')
        elif action == 'update':
            # CRUD - UPDATE: change the type, description, and rate; quotes already submitted keep the rate they were given,
            # because each quote saved its own copy in QuoteAppliedPricingRule.applied_pricing
            rule.pricing_rule_type = rule_type
            rule.pricing_rule_description = description
            rule.pricing_rule_rate = round(rate, 2)
            db.session.commit()
            flash(f'{description} was updated. Quotes already submitted keep the rate they were given.', 'success')
        else:
            flash('Invalid request. Please try again.', 'error')

        # Reload the page (redirecting after a POST stops the browser from re-sending the form on refresh)
        return redirect(url_for('pricingRules'))

    # ----- Page opened normally (GET) -----
    # CRUD - READ: every rule, grouped by type (filter_by type, then oldest first inside each type)
    rules = []
    for each_type in rule_types:
        rules = rules + PricingRule.query.filter_by(pricing_rule_type=each_type).order_by(
            PricingRule.pricing_rule_id).all()

    # Which rules are already on a submitted quote (those can't be deleted, so past quotes still show what they used)
    used_rule_ids = []
    for each_applied_rule in QuoteAppliedPricingRule.query.all():
        used_rule_ids.append(each_applied_rule.pricing_rule_id)

    # Edit mode: ?edit=<id> in the address fills the form with that rule (edit_rule stays None when adding)
    edit_rule = None
    if request.args.get('edit'):
        edit_rule = PricingRule.query.filter_by(pricing_rule_id=request.args.get('edit')).first()

    # ----- Estimate check -----
    # The dropdowns: materials, design patterns (Detail rules starting with "Pattern - "), and the travel rule
    material_rules = PricingRule.query.filter_by(pricing_rule_type='Material').order_by(
        PricingRule.pricing_rule_id).all()
    pattern_rules = []
    travel_rule = None
    for each_rule in PricingRule.query.filter_by(pricing_rule_type='Detail').order_by(
            PricingRule.pricing_rule_id).all():
        if each_rule.pricing_rule_description.startswith('Pattern - '):
            pattern_rules.append(each_rule)
        elif each_rule.pricing_rule_description.startswith('Travel'):
            travel_rule = each_rule

    # check stays None until the owner clicks Run Check (which adds width, height, etc. to the address)
    check = None
    if request.args.get('width'):
        base_rule = PricingRule.query.filter_by(pricing_rule_type='Dimension').first()
        material_rule = PricingRule.query.filter_by(pricing_rule_id=request.args.get('material')).first()
        pattern_rule = PricingRule.query.filter_by(pricing_rule_id=request.args.get('pattern')).first()
        try:
            width = float(request.args.get('width'))
            height = float(request.args.get('height'))
            distance = float(request.args.get('distance') or 0)  # empty distance counts as 0 miles
        except ValueError:
            width = 0
        if width <= 0 or height <= 0 or not base_rule or not material_rule or not pattern_rule:
            flash('Enter a width, height, material, and pattern to run the estimate check.', 'error')
        else:
            wall_area = round(width * height, 2)
            # The travel multiplier only applies to sites more than 30 miles from Bethesda
            use_travel = None
            if travel_rule and distance > 30:
                use_travel = travel_rule
            check = {'wall_area': clean_number(wall_area), 'travel': use_travel,
                     'estimate': calculate_estimate(wall_area, base_rule, material_rule, pattern_rule, use_travel)}

    return render_template('pricing-rules.html', badge_counts=get_badge_counts(), rules=rules, rule_types=rule_types,
                           used_rule_ids=used_rule_ids,
                           edit_rule=edit_rule, material_rules=material_rules, pattern_rules=pattern_rules,
                           check=check)


# Delete a pricing rule (/delete-pricing-rule/<pricing_rule_id>): the Delete button's popup on Pricing Rules sends a POST here
# CRUD - DELETE, with two safety checks (same idea as deleteProduct):
#   - a rule used on a submitted quote is kept, so that quote's estimate breakdown still shows every rule it used
#   - the base rate can't be deleted, because every estimate needs it
@app.route('/delete-pricing-rule/<int:pricing_rule_id>', methods=['POST'])
@login_required
@role_required(['OWNER'])
def deletePricingRule(pricing_rule_id):
    rule = PricingRule.query.filter_by(pricing_rule_id=pricing_rule_id).first()
    # Is this rule on any quote? (QuoteAppliedPricingRule points to it with a foreign key)
    applied_rule = QuoteAppliedPricingRule.query.filter_by(pricing_rule_id=pricing_rule_id).first()

    if not rule:
        flash('The rule you selected could not be found.', 'error')
    elif applied_rule:
        flash(f'{rule.pricing_rule_description} is used on submitted quotes and cannot be deleted. '
              f'Edit its rate instead; past quotes keep the rate they were given.', 'error')
    elif rule.pricing_rule_type == 'Dimension':
        flash('The base rate is used by every estimate and cannot be deleted. Edit its rate instead.', 'error')
    else:
        db.session.delete(rule)
        db.session.commit()
        flash(f'{rule.pricing_rule_description} was deleted.', 'removed')
    return redirect(url_for('pricingRules'))


# The five business details on Company Info. Each one is saved as its own ChatbotKnowledgeBase row
# (type 'Company Info', topic = the label below), with the question written the way a customer would ask the chatbot,
# so the Ask Lukelli chatbot can answer these too
#   field = the name of the box on the form, label = what the box is called, question = what a customer would ask
business_details = [
    {'field': 'address', 'label': 'Address', 'question': 'Where is Lukelli located?'},
    {'field': 'email', 'label': 'Email', 'question': 'What is Lukelli\'s email address?'},
    {'field': 'phone', 'label': 'Phone', 'question': 'What is Lukelli\'s phone number?'},
    {'field': 'hours', 'label': 'Hours', 'question': 'What are Lukelli\'s business hours?'},
    {'field': 'service_area', 'label': 'Service area', 'question': 'What areas does Lukelli serve?'}
]

# The two kinds of FAQ answers (same as the chatbot record types in the ERD)
faq_types = ['Accent Wall', 'Merchandise']


# Company Info and FAQ (/company-info): business details and the owner-approved FAQ answers (ChatbotKnowledgeBase table)
# The page has three forms, and the hidden action field says which one was sent:
#   'business'   = Save Changes on Business details (CRUD - UPDATE each detail, or CREATE it if it isn't saved yet)
#   'add_faq'    = Add FAQ (CRUD - CREATE)
#   'update_faq' = Save FAQ after clicking Edit (?edit=<id> in the address fills the form; CRUD - UPDATE)
# Deleting an FAQ is handled by deleteFaq below
# Owner only: employees and customers get the Access Denied page
@app.route('/company-info', methods=['GET', 'POST'])
@login_required
@role_required(['OWNER'])
def companyInfo():
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'business':
            # Every business detail is required (the boxes are required on the page too)
            for each_detail in business_details:
                if not request.form.get(each_detail['field'], '').strip():
                    flash(f'Enter the business {each_detail["label"].lower()} before saving.', 'error')
                    return redirect(url_for('companyInfo'))

            for each_detail in business_details:
                answer = request.form.get(each_detail['field']).strip()
                # Find this detail's saved row (type 'Company Info' and topic like 'Address')
                entry = ChatbotKnowledgeBase.query.filter_by(chatbot_knowledge_type='Company Info',
                                                             chatbot_knowledge_topic=each_detail['label']).first()
                if entry:
                    # CRUD - UPDATE: only touch it (and its Updated date) if the owner actually changed it
                    if entry.chatbot_knowledge_answer_text != answer:
                        entry.chatbot_knowledge_answer_text = answer
                        entry.chatbot_knowledge_last_updated = dt.now()
                else:
                    # CRUD - CREATE: this detail wasn't saved yet, so make its row
                    entry = ChatbotKnowledgeBase(chatbot_knowledge_topic=each_detail['label'],
                                                 chatbot_knowledge_question=each_detail['question'],
                                                 chatbot_knowledge_answer_text=answer,
                                                 chatbot_knowledge_type='Company Info',
                                                 chatbot_knowledge_last_updated=dt.now())
                    db.session.add(entry)
            db.session.commit()  # saves all five details together
            flash('Business details were saved.', 'success')
            return redirect(url_for('companyInfo'))

        elif action in ['add_faq', 'update_faq']:
            topic = request.form.get('topic', '').strip()
            faq_type = request.form.get('type', '')
            question = request.form.get('question', '').strip()
            answer = request.form.get('answer', '').strip()

            # When editing, find the FAQ being changed (Company Info rows can't be edited from this form)
            entry = None
            if action == 'update_faq':
                entry = ChatbotKnowledgeBase.query.filter_by(
                    chatbot_knowledge_base_id=request.form.get('chatbot_knowledge_base_id')).first()
                if not entry or entry.chatbot_knowledge_type not in faq_types:
                    flash('The FAQ you selected could not be found.', 'error')
                    return redirect(url_for('companyInfo'))

            # Check every box was filled in and fits the column sizes in models.py
            error = None
            if not topic or len(topic) > 50:
                error = 'Enter a topic (up to 50 characters).'
            elif faq_type not in faq_types:
                error = 'Choose Accent Wall or Merchandise.'
            elif not question or len(question) > 200:
                error = 'Enter a question (up to 200 characters).'
            elif not answer or len(answer) > 1000:
                error = 'Enter an answer (up to 1,000 characters).'

            if error:
                flash(error, 'error')
                if entry:
                    return redirect(url_for('companyInfo', edit=entry.chatbot_knowledge_base_id))
                return redirect(url_for('companyInfo'))

            if action == 'add_faq':
                # CRUD - CREATE: a new approved answer, dated today
                entry = ChatbotKnowledgeBase(chatbot_knowledge_topic=topic, chatbot_knowledge_question=question,
                                             chatbot_knowledge_answer_text=answer, chatbot_knowledge_type=faq_type,
                                             chatbot_knowledge_last_updated=dt.now())
                db.session.add(entry)
                flash('The FAQ was added.', 'success')
            else:
                # CRUD - UPDATE: change the FAQ and move its Updated date to today
                entry.chatbot_knowledge_topic = topic
                entry.chatbot_knowledge_type = faq_type
                entry.chatbot_knowledge_question = question
                entry.chatbot_knowledge_answer_text = answer
                entry.chatbot_knowledge_last_updated = dt.now()
                flash('The FAQ was updated.', 'success')
            db.session.commit()
            return redirect(url_for('companyInfo'))

        # Defensive check: no known action was sent, so the form didn't come from this page
        flash('Invalid request. Please try again.', 'error')
        return redirect(url_for('companyInfo'))

    # ----- Page opened normally (GET) -----
    # CRUD - READ: every saved entry, newest update first, split into the business details and the FAQ list
    business = {}  # e.g., business['phone'] = '(202) 960-0890'
    faqs = []
    entries = ChatbotKnowledgeBase.query.order_by(ChatbotKnowledgeBase.chatbot_knowledge_last_updated.desc()).all()
    for each_entry in entries:
        if each_entry.chatbot_knowledge_type == 'Company Info':
            for each_detail in business_details:
                if each_detail['label'] == each_entry.chatbot_knowledge_topic:
                    business[each_detail['field']] = each_entry.chatbot_knowledge_answer_text
        else:
            faqs.append(each_entry)

    # Edit mode: ?edit=<id> fills the FAQ form with that FAQ (edit_faq stays None when adding)
    edit_faq = None
    if request.args.get('edit'):
        edit_faq = ChatbotKnowledgeBase.query.filter_by(chatbot_knowledge_base_id=request.args.get('edit')).first()
        if edit_faq and edit_faq.chatbot_knowledge_type not in faq_types:
            edit_faq = None

    return render_template('company-info.html', badge_counts=get_badge_counts(), business=business,
                           business_details=business_details,
                           faqs=faqs, faq_types=faq_types, edit_faq=edit_faq)


# Delete an FAQ (/delete-faq/<chatbot_knowledge_base_id>): the Delete popup on Company Info sends a POST here (CRUD - DELETE)
@app.route('/delete-faq/<int:chatbot_knowledge_base_id>', methods=['POST'])
@login_required
@role_required(['OWNER'])
def deleteFaq(chatbot_knowledge_base_id):
    entry = ChatbotKnowledgeBase.query.filter_by(chatbot_knowledge_base_id=chatbot_knowledge_base_id).first()
    # Only FAQs can be deleted here; the business details always stay (they are edited, not deleted)
    if not entry or entry.chatbot_knowledge_type not in faq_types:
        flash('The FAQ you selected could not be found.', 'error')
        return redirect(url_for('companyInfo'))

    # Past chatbot conversations that used this answer keep their saved text, but stop pointing to the deleted FAQ
    # (chatbot_knowledge_base_id is allowed to be empty in ChatbotRecord, "zero or one" in the ERD)
    for each_record in ChatbotRecord.query.filter_by(chatbot_knowledge_base_id=chatbot_knowledge_base_id).all():
        each_record.chatbot_knowledge_base_id = None

    db.session.delete(entry)
    db.session.commit()
    flash('The FAQ was deleted.', 'removed')
    return redirect(url_for('companyInfo'))


# Customer Reviews (/admin-reviews): every star rating customers left, read from the CustomerReview table (CRUD - READ)
# The summary cards at the top always count every review (average stars, total, and each type);
# the Review type filter uses method="get" (e.g., /admin-reviews?type=Merchandise) and only narrows the table below
# Owner only: employees and customers get the Access Denied page
@app.route('/admin-reviews')
@login_required
@role_required(['OWNER'])
def adminReviews():
    # The two review types (the same values the Leave a Review form sends)
    review_types = ['Accent wall', 'Merchandise']
    selected_type = request.args.get('type', '')  # '' means All reviews

    # Every review joined to the customer who left it, newest first (same join and add_entity pattern as get_all_quotes);
    # each result is a pair: (the CustomerReview row, its CustomerRecord row)
    all_reviews = CustomerReview.query.join(CustomerRecord, CustomerReview.customer_id == CustomerRecord.customer_id) \
        .add_entity(CustomerRecord) \
        .order_by(CustomerReview.customer_review_date.desc()) \
        .all()

    # ----- Summary numbers -----
    # Add up the stars and count the reviews, overall and for each type
    total_reviews = 0
    total_stars = 0
    type_counts = {'Accent wall': 0, 'Merchandise': 0}
    type_stars = {'Accent wall': 0, 'Merchandise': 0}
    for each_review, each_customer in all_reviews:
        total_reviews = total_reviews + 1
        total_stars = total_stars + each_review.customer_review_rating
        if each_review.customer_review_type in type_counts:
            type_counts[each_review.customer_review_type] = type_counts[each_review.customer_review_type] + 1
            type_stars[each_review.customer_review_type] = type_stars[each_review.customer_review_type] + \
                                                           each_review.customer_review_rating

    # Average = total stars / number of reviews, rounded to one decimal (e.g., 4.7);
    # None when there are no reviews yet, so the page can say "No reviews yet" instead of dividing by zero
    average_rating = None
    if total_reviews > 0:
        average_rating = round(total_stars / total_reviews, 1)
    type_averages = {}
    for each_type in review_types:
        type_averages[each_type] = None
        if type_counts[each_type] > 0:
            type_averages[each_type] = round(type_stars[each_type] / type_counts[each_type], 1)

    # ----- Table rows -----
    # Keep only the chosen type (or every review when All reviews is picked)
    reviews = []
    for each_review, each_customer in all_reviews:
        if not selected_type or each_review.customer_review_type == selected_type:
            reviews.append((each_review, each_customer))

    return render_template('admin-reviews.html', badge_counts=get_badge_counts(), reviews=reviews,
                           review_types=review_types,
                           selected_type=selected_type, total_reviews=total_reviews,
                           average_rating=average_rating, type_counts=type_counts, type_averages=type_averages)


# Shared Lukelli look for every Analytics chart (written once and used by all four charts: DRY principle)
# update_layout, update_xaxes, and update_yaxes are the same Plotly functions the Module 13 sample uses to adjust its charts
# One color per business process, so every chart about the same process matches (and the page's heading squares
# use the same colors): walnut for the merchandise store, slate blue for accent wall quotes
MERCHANDISE_COLOR = '#4b2f23'
QUOTE_COLOR = '#4d7187'


def style_chart(figure):
    # simple_white is Plotly's plain white theme (no blue-gray plot area); the transparent backgrounds let the white
    # card show through, and the font and colors match style.css (Helvetica Neue body text, dark walnut titles)
    figure.update_layout(template='simple_white', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                         font={'family': 'Helvetica Neue, Arial, Helvetica, sans-serif', 'size': 13,
                               'color': '#2b211b'},
                         title={'x': 0.5, 'font': {'size': 16, 'color': '#2e2017'}},
                         margin={'l': 20, 'r': 30, 't': 60, 'b': 20}, height=340, showlegend=False)
    # Flat (not slanted) axis labels, thin tan axis lines and gridlines (the same tan as the site's card borders),
    # and automargin so long labels get the room they need
    figure.update_xaxes(tickangle=0, linecolor='#e6ddd2', ticks='', automargin=True)
    figure.update_yaxes(linecolor='#e6ddd2', ticks='', automargin=True)
    return figure


# Analytics Dashboard (/analytics-dashboard): four charts showing how Lukelli's inventory, quotes, and sales are doing
# (same steps as the Module 13 Analytics Dashboard for each chart: query the database, put the results in a pandas
# DataFrame, build the chart with plotly.express, and turn it into JSON that the page draws with Plotly.newPlot)
# Read-only, so the owner and employees can both see it; customers get the Access Denied page
@app.route('/analytics-dashboard')
@login_required
@role_required(['OWNER', 'EMPLOYEE'])
def analyticsDashboard():
    # ---------- Merchandise Store (top row, walnut) ----------
    # Current Stock by Product (horizontal bar chart, so long product names read across instead of slanting):
    # each Active product's stock, so a sold-out product shows a 0
    qry_stock = db.session.query(
        MerchandiseInventoryRecord.merch_product_name.label('product_names'),
        MerchandiseInventoryRecord.merch_stock_quantity.label('stock_quantities')
    ) \
        .filter(MerchandiseInventoryRecord.merch_product_status == 'Active') \
        .order_by(MerchandiseInventoryRecord.merch_product_name) \
        .all()

    df_stock = pd.DataFrame(qry_stock, columns=['product_names', 'stock_quantities'])

    stock_figure = px.bar(data_frame=df_stock, x='stock_quantities', y='product_names', orientation='h',
                          title='Current Stock by Product',
                          labels={'product_names': '', 'stock_quantities': 'In stock'},
                          color_discrete_sequence=[MERCHANDISE_COLOR], text='stock_quantities')
    style_chart(stock_figure)
    # Products listed top to bottom in name order; whole numbers on the stock axis (dtick=1) with tan gridlines;
    # each bar's number shows just past its end, and hovering shows the product and its stock
    stock_figure.update_yaxes(autorange='reversed')
    stock_figure.update_xaxes(dtick=1, showgrid=True, gridcolor='#e6ddd2')
    stock_figure.update_traces(textposition='outside', cliponaxis=False, width=0.55,
                               hovertemplate='%{y}: %{x} in stock<extra></extra>')
    stock_figure_JSON = stock_figure.to_json()

    # Merchandise Sales by Month (line chart): func.sum adds up the approved payments in each month, and func.round keeps
    # the totals to cents; strftime('%Y-%m') turns each payment date into its year and month (e.g., 2026-10)
    qry_sales_by_month = db.session.query(
        func.strftime('%Y-%m', MerchandisePayment.payment_date).label('payment_month'),
        func.round(func.sum(MerchandisePayment.payment_amount), 2).label('sales_totals')
    ) \
        .filter(MerchandisePayment.payment_status == 'Approved') \
        .group_by('payment_month') \
        .order_by('payment_month') \
        .all()

    df_sales_by_month = pd.DataFrame(qry_sales_by_month, columns=['payment_month', 'sales_totals'])

    sales_by_month_figure = px.line(df_sales_by_month, x='payment_month', y='sales_totals',
                                    title='Merchandise Sales by Month', markers=True,
                                    labels={'payment_month': '', 'sales_totals': 'Sales'},
                                    color_discrete_sequence=[MERCHANDISE_COLOR])
    style_chart(sales_by_month_figure)
    # One flat label per month with the year on a second line ("Jul" over "2026", so the labels fit side by side even
    # on a phone), dollar signs on the sales axis, tan gridlines, a thicker line with larger points,
    # and hovering shows the month and its sales to the cent
    sales_by_month_figure.update_xaxes(dtick='M1', tickformat='%b<br>%Y')
    sales_by_month_figure.update_yaxes(tickprefix='$', showgrid=True, gridcolor='#e6ddd2', rangemode='tozero')
    sales_by_month_figure.update_traces(line_width=3, marker_size=8,
                                        hovertemplate='%{x|%b %Y}: $%{y:,.2f}<extra></extra>')
    sales_by_month_figure_JSON = sales_by_month_figure.to_json()

    # ---------- Accent Wall Quotes (bottom row, slate blue) ----------
    # Quote Requests by Status (horizontal bar chart): func.count counts the quotes in each status made by group_by
    qry_quote_status = db.session.query(
        QuoteRequest.quote_status.label('statuses'),
        func.count(QuoteRequest.quote_request_id).label('quote_counts')
    ) \
        .group_by(QuoteRequest.quote_status) \
        .all()

    df_quote_status = pd.DataFrame(qry_quote_status, columns=['statuses', 'quote_counts'])

    # category_orders lists the statuses in the order a quote moves through them (the same order as the Quote Dashboard)
    quote_status_figure = px.bar(data_frame=df_quote_status, x='quote_counts', y='statuses', orientation='h',
                                 title='Quote Requests by Status',
                                 labels={'statuses': '', 'quote_counts': 'Quotes'},
                                 category_orders={'statuses': list(quote_status_classes)},
                                 color_discrete_sequence=[QUOTE_COLOR], text='quote_counts')
    style_chart(quote_status_figure)
    quote_status_figure.update_xaxes(dtick=1, showgrid=True, gridcolor='#e6ddd2')
    quote_status_figure.update_traces(textposition='outside', cliponaxis=False, width=0.55,
                                      hovertemplate='%{y}: %{x} quotes<extra></extra>')
    quote_status_figure_JSON = quote_status_figure.to_json()

    # Quote Requests by Month (line chart): same as Module 13's Orders by Month, using each quote's request date
    qry_quotes_by_month = db.session.query(
        func.strftime('%Y-%m', QuoteRequest.quote_request_date).label('request_month'),
        func.count(QuoteRequest.quote_request_id).label('quote_counts')
    ) \
        .group_by('request_month') \
        .order_by('request_month') \
        .all()

    df_quotes_by_month = pd.DataFrame(qry_quotes_by_month, columns=['request_month', 'quote_counts'])

    quotes_by_month_figure = px.line(df_quotes_by_month, x='request_month', y='quote_counts',
                                     title='Quote Requests by Month', markers=True,
                                     labels={'request_month': '', 'quote_counts': 'Quotes'},
                                     color_discrete_sequence=[QUOTE_COLOR])
    style_chart(quotes_by_month_figure)
    quotes_by_month_figure.update_xaxes(dtick='M1', tickformat='%b<br>%Y')
    quotes_by_month_figure.update_yaxes(dtick=1, showgrid=True, gridcolor='#e6ddd2', rangemode='tozero')
    quotes_by_month_figure.update_traces(line_width=3, marker_size=8,
                                         hovertemplate='%{x|%b %Y}: %{y} quotes<extra></extra>')
    quotes_by_month_figure_JSON = quotes_by_month_figure.to_json()

    return render_template('analytics-dashboard.html', badge_counts=get_badge_counts(),
                           stock_graph=stock_figure_JSON,
                           quote_status_graph=quote_status_figure_JSON,
                           sales_by_month_graph=sales_by_month_figure_JSON,
                           quotes_by_month_graph=quotes_by_month_figure_JSON)


# ---------- Error page ----------

# Page Not Found: this route lets us preview the 404 page directly. The error handler below
# also shows this page when a visitor requests an address that has no matching route.
@app.route('/page-not-found')
def pageNotFound():
    return render_template('404.html')


# Error handler for addresses that don't exist: Flask runs this whenever a visitor types or follows a link to an address
# that doesn't match any route above, so they see the styled Lukelli 404 page instead of Flask's plain "Not Found" page
# error: the details of the 404 error that Flask passes in (required by @app.errorhandler, even though it isn't used here)
# returning 404 as the second value sends the correct "not found" status code to the browser along with the page
@app.errorhandler(404)
def notFound(error):
    return render_template('404.html'), 404


if __name__ == '__main__':
    app.run(port=5007)
