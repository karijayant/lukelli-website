from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


# CustomerRecord: one customer and their sign-in details
# Cardinality (ERD): one customer -> zero or many QuoteRequests, MerchandiseOrders, CustomerReviews, and ChatbotRecords
class CustomerRecord(db.Model):
    __tablename__ = "customer_record"

    customer_id = db.Column(db.Integer, primary_key=True)  # customerID (PK): assigned automatically (1, 2, 3...)
    customer_f_name = db.Column(db.String(30), nullable=False)  # customerFName
    customer_l_name = db.Column(db.String(50), nullable=False)  # customerLName
    customer_email = db.Column(db.String(100), unique=True,
                               nullable=False)  # customerEmail: unique so two accounts can't share one email
    customer_password_hash = db.Column(db.String(200),
                                       nullable=False)  # customerPasswordHash: stores only the hashed password, never the real one
    customer_address = db.Column(db.String(200),
                                 nullable=True)  # customerAddress: current address; each order keeps its own shipping address (merch_shipping_address), and quote installation addresses are kept in quoteDetails
    customer_phone = db.Column(db.String(20),
                               nullable=False)  # customerPhone: String keeps formatting like (227) 292-1878

    def __init__(self, customer_f_name, customer_l_name, customer_email, customer_password_hash, customer_address,
                 customer_phone):
        self.customer_f_name = customer_f_name
        self.customer_l_name = customer_l_name
        self.customer_email = customer_email
        self.customer_password_hash = customer_password_hash
        self.customer_address = customer_address
        self.customer_phone = customer_phone

    def __repr__(self):
        return f"{self.customer_f_name} {self.customer_l_name}"


# QuoteRequest: one accent wall quote, from submission through the customer's decision
# Cardinality (ERD): each quote belongs to exactly one customer; one quote -> zero or many QuoteAppliedPricingRules and QuoteDeposits
class QuoteRequest(db.Model):
    __tablename__ = "quote_request"

    quote_request_id = db.Column(db.Integer,
                                 primary_key=True)  # quoteRequestID (PK): the quote number shown to the customer and owner
    quote_request_date = db.Column(db.DateTime,
                                   nullable=False)  # quoteRequestDate: set when submitted, so the owner reviews requests in order
    quote_dimensions = db.Column(db.String(50), nullable=False)  # quoteDimensions: wall width and height
    quote_materials = db.Column(db.String(50),
                                nullable=False)  # quoteMaterials: natural wood, stained wood, black, white, blue, or custom
    quote_details = db.Column(db.String(1000),
                              nullable=False)  # quoteDetails: design pattern, customization notes, and installation address
    quote_automated_estimate = db.Column(db.Float,
                                         nullable=False)  # quoteAutomatedEstimate: calculated from the pricing rules; never edited by the owner
    quote_approved_amount = db.Column(db.Float,
                                      nullable=True)  # quoteApprovedAmount: empty until the owner approves the quote
    quote_status = db.Column(db.String(40),
                             nullable=False)  # quoteStatus: pending review, additional information required, approved, accepted, declined, or paid
    quote_decision_date = db.Column(db.DateTime,
                                    nullable=True)  # quoteDecisionDate: empty until the customer accepts or declines
    quote_owner_viewed_date = db.Column(db.DateTime,
                                        nullable=True)  # quoteOwnerViewedDate: last time the owner opened this quote; dashboard notifications from before this count as addressed
    customer_id = db.Column(db.Integer, db.ForeignKey('customer_record.customer_id'),
                            nullable=False)  # customerID (FK): nullable=False because every quote has exactly one customer

    # Approved amount and decision date start empty, and every new quote starts as Pending Review (CRUD matrix, Process 1.3)
    def __init__(self, quote_request_date, quote_dimensions, quote_materials, quote_details, quote_automated_estimate,
                 customer_id):
        self.quote_request_date = quote_request_date
        self.quote_dimensions = quote_dimensions
        self.quote_materials = quote_materials
        self.quote_details = quote_details
        self.quote_automated_estimate = quote_automated_estimate
        self.quote_approved_amount = None
        self.quote_status = 'Pending Review'
        self.quote_decision_date = None
        self.quote_owner_viewed_date = None
        self.customer_id = customer_id

    def __repr__(self):
        return f"Q-{self.quote_request_id}"


# PricingRule: one rule the automated estimate uses (dimension, material, or detail rate)
# Cardinality (ERD): one pricing rule -> zero or many QuoteAppliedPricingRules
class PricingRule(db.Model):
    __tablename__ = "pricing_rule"

    pricing_rule_id = db.Column(db.Integer, primary_key=True)  # pricingRuleID (PK)
    pricing_rule_type = db.Column(db.String(20), nullable=False)  # pricingRuleType: dimension, material, or detail
    pricing_rule_description = db.Column(db.String(100),
                                         nullable=False)  # pricingRuleDescription: what the rule charges for
    pricing_rule_rate = db.Column(db.Float, nullable=False)  # pricingRuleRate: the rate applied in the estimate

    def __init__(self, pricing_rule_type, pricing_rule_description, pricing_rule_rate):
        self.pricing_rule_type = pricing_rule_type
        self.pricing_rule_description = pricing_rule_description
        self.pricing_rule_rate = pricing_rule_rate

    def __repr__(self):
        return f"{self.pricing_rule_description}"


# QuoteAppliedPricingRule: associative entity that resolves the many-to-many between QuoteRequest and PricingRule
# Cardinality (ERD): each row belongs to exactly one quote and exactly one pricing rule
class QuoteAppliedPricingRule(db.Model):
    __tablename__ = "quote_applied_pricing_rule"

    quote_applied_pricing_rule_id = db.Column(db.Integer, primary_key=True)  # quoteAppliedPricingRuleID (PK)
    applied_pricing = db.Column(db.Float,
                                nullable=False)  # appliedPricing: the rate used for this quote, kept even if the rule's rate changes later
    pricing_rule_id = db.Column(db.Integer, db.ForeignKey('pricing_rule.pricing_rule_id'),
                                nullable=False)  # pricingRuleID (FK)
    quote_request_id = db.Column(db.Integer, db.ForeignKey('quote_request.quote_request_id'),
                                 nullable=False)  # quoteRequestID (FK)

    def __init__(self, applied_pricing, pricing_rule_id, quote_request_id):
        self.applied_pricing = applied_pricing
        self.pricing_rule_id = pricing_rule_id
        self.quote_request_id = quote_request_id

    def __repr__(self):
        return f"{self.applied_pricing}"


# QuoteDeposit: one deposit payment attempt on an accepted quote
# Cardinality (ERD): each deposit belongs to exactly one quote
class QuoteDeposit(db.Model):
    __tablename__ = "quote_deposit"

    quote_deposit_id = db.Column(db.Integer, primary_key=True)  # quoteDepositID (PK)
    deposit_amount = db.Column(db.Float, nullable=False)  # depositAmount: 30% of the approved amount
    deposit_status = db.Column(db.String(20), nullable=False)  # depositStatus: pending, approved, or declined
    deposit_date = db.Column(db.DateTime, nullable=False)  # depositDate
    # These extra web fields are not part of the ERD. PayPal's order ID identifies the checkout, and its capture ID
    # identifies the collected charge. Saving both on this attempt lets the team trace a receipt to PayPal, while
    # separate rows preserve the history when a customer retries a declined deposit.
    paypal_order_id = db.Column(db.String(100), nullable=True)
    paypal_capture_id = db.Column(db.String(100), nullable=True)
    quote_request_id = db.Column(db.Integer, db.ForeignKey('quote_request.quote_request_id'),
                                 nullable=False)  # quoteRequestID (FK)

    # Start each deposit attempt as Pending. The capture route changes it to Approved or Declined after PayPal responds.
    def __init__(self, deposit_amount, deposit_date, quote_request_id):
        self.deposit_amount = deposit_amount
        self.deposit_status = 'Pending'
        self.deposit_date = deposit_date
        self.paypal_order_id = None
        self.paypal_capture_id = None
        self.quote_request_id = quote_request_id

    def __repr__(self):
        return f"{self.deposit_amount} ({self.deposit_status})"


# MerchandiseInventoryRecord: one store product and its stock (CRUD demonstration entity)
# Cardinality (ERD): one product -> zero or many MerchandiseOrderItems
class MerchandiseInventoryRecord(db.Model):
    __tablename__ = "merchandise_inventory_record"

    merch_inventory_record_id = db.Column(db.Integer, primary_key=True)  # merchInventoryRecordID (PK)
    merch_product_name = db.Column(db.String(100), nullable=False)  # merchProductName
    merch_product_type = db.Column(db.String(30),
                                   nullable=False)  # merchProductType: used by the store's product type filter
    merch_stock_quantity = db.Column(db.Integer, nullable=False)  # merchStockQuantity: 0 means sold out
    # Status says whether customers can shop for this product; stock says how many are available now. Keeping them separate lets an Active product be Sold out temporarily, while a Discontinued product is hidden from the store but kept for past orders.
    merch_product_status = db.Column(db.String(20), nullable=False, default='Active')
    merch_price = db.Column(db.Float, nullable=False)  # merchPrice
    # Added to the web implementation (not in the ERD) to address Benchmark 1 feedback: the owner enters these on Edit Product
    # and customers see them on the product page; nullable=True because the owner can fill them in after the product is created
    merch_product_description = db.Column(db.String(500), nullable=True)  # what the product is and how it is used
    merch_product_dimensions = db.Column(db.String(50), nullable=True)  # fixed size, e.g., 20 x 20 in
    merch_product_materials = db.Column(db.String(100), nullable=True)  # what it is made of, e.g., walnut
    merch_product_photo = db.Column(db.String(100),
                                    nullable=True)  # file name only; the image itself is saved in static/images/products

    def __init__(self, merch_product_name, merch_product_type, merch_stock_quantity, merch_price,
                 merch_product_description, merch_product_dimensions, merch_product_materials, merch_product_photo,
                 merch_product_status='Active'):
        self.merch_product_name = merch_product_name
        self.merch_product_type = merch_product_type
        self.merch_stock_quantity = merch_stock_quantity
        self.merch_product_status = merch_product_status
        self.merch_price = merch_price
        self.merch_product_description = merch_product_description
        self.merch_product_dimensions = merch_product_dimensions
        self.merch_product_materials = merch_product_materials
        self.merch_product_photo = merch_product_photo

    def __repr__(self):
        return f"{self.merch_product_name}"


# MerchandiseOrder: one customer's store order
# Cardinality (ERD): each order belongs to exactly one customer; one order -> one or many MerchandiseOrderItems and zero or many MerchandisePayments
class MerchandiseOrder(db.Model):
    __tablename__ = "merchandise_order"

    merchandise_order_id = db.Column(db.Integer, primary_key=True)  # merchandiseOrderID (PK): the order number
    merch_order_date = db.Column(db.DateTime, nullable=False)  # merchOrderDate
    merch_order_status = db.Column(db.String(30),
                                   nullable=False)  # merchOrderStatus: order received or payment confirmed
    # Added shipping address to the web implementation (not in the ERD): the address this order ships to, saved with the order,
    # so a later change to the customer's address does not change where an earlier order was sent
    merch_shipping_address = db.Column(db.String(200), nullable=False)
    # Added to the web implementation (not in the ERD): the last time the owner opened this order on Order Details;
    # dashboard notifications from before this time count as read (same idea as quote_owner_viewed_date on QuoteRequest)
    merch_order_owner_viewed_date = db.Column(db.DateTime, nullable=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer_record.customer_id'), nullable=False)  # customerID (FK)

    # Every order is created as Order Received until payment is confirmed, and starts unread (the owner hasn't opened it yet)
    def __init__(self, merch_order_date, merch_shipping_address, customer_id):
        self.merch_order_date = merch_order_date
        self.merch_order_status = 'Order Received'
        self.merch_shipping_address = merch_shipping_address
        self.merch_order_owner_viewed_date = None
        self.customer_id = customer_id

    def __repr__(self):
        return f"Order {self.merchandise_order_id}"


# MerchandiseOrderItem: associative entity that resolves the many-to-many between MerchandiseOrder and MerchandiseInventoryRecord
# Cardinality (ERD): each line item belongs to exactly one order and exactly one product
class MerchandiseOrderItem(db.Model):
    __tablename__ = "merchandise_order_item"

    merchandise_order_item_id = db.Column(db.Integer, primary_key=True)  # merchandiseOrderItemID (PK)
    order_quantity = db.Column(db.Integer, nullable=False)  # orderQuantity
    order_price = db.Column(db.Float,
                            nullable=False)  # orderPrice: price at the time of purchase, kept even if merchPrice changes later
    merch_inventory_record_id = db.Column(db.Integer,
                                          db.ForeignKey('merchandise_inventory_record.merch_inventory_record_id'),
                                          nullable=False)  # merchInventoryRecordID (FK)
    merchandise_order_id = db.Column(db.Integer, db.ForeignKey('merchandise_order.merchandise_order_id'),
                                     nullable=False)  # merchandiseOrderID (FK)

    def __init__(self, order_quantity, order_price, merch_inventory_record_id, merchandise_order_id):
        self.order_quantity = order_quantity
        self.order_price = order_price
        self.merch_inventory_record_id = merch_inventory_record_id
        self.merchandise_order_id = merchandise_order_id

    def __repr__(self):
        return f"{self.order_quantity} x {self.order_price}"


# MerchandisePayment: one payment attempt on a store order
# Cardinality (ERD): each payment belongs to exactly one order
class MerchandisePayment(db.Model):
    __tablename__ = "merchandise_payment"

    merch_payment_id = db.Column(db.Integer, primary_key=True)  # merchPaymentID (PK)
    payment_amount = db.Column(db.Float, nullable=False)  # paymentAmount
    payment_status = db.Column(db.String(20), nullable=False)  # paymentStatus: pending, approved, or declined
    payment_date = db.Column(db.DateTime, nullable=False)  # paymentDate
    # These extra web fields are not part of the ERD. PayPal's order ID identifies the checkout, and its capture ID
    # identifies the collected charge. Saving both on this attempt lets the team trace a receipt to PayPal, while
    # separate rows preserve the history when a customer retries a declined store payment.
    paypal_order_id = db.Column(db.String(100), nullable=True)
    paypal_capture_id = db.Column(db.String(100), nullable=True)
    merchandise_order_id = db.Column(db.Integer, db.ForeignKey('merchandise_order.merchandise_order_id'),
                                     nullable=False)  # merchandiseOrderID (FK)

    # Start each store payment attempt as Pending. The capture route changes it to Approved or Declined after PayPal responds.
    def __init__(self, payment_amount, payment_date, merchandise_order_id):
        self.payment_amount = payment_amount
        self.payment_status = 'Pending'
        self.payment_date = payment_date
        self.paypal_order_id = None
        self.paypal_capture_id = None
        self.merchandise_order_id = merchandise_order_id

    def __repr__(self):
        return f"{self.payment_amount} ({self.payment_status})"


# CustomerReview: one optional star rating after an installation or delivery
# Cardinality (ERD): each review belongs to exactly one customer
class CustomerReview(db.Model):
    __tablename__ = "customer_review"

    customer_review_id = db.Column(db.Integer, primary_key=True)  # customerReviewID (PK)
    customer_review_rating = db.Column(db.Integer, nullable=False)  # customerReviewRating: 1 to 5 stars
    customer_review_date = db.Column(db.DateTime, nullable=False)  # customerReviewDate
    customer_review_type = db.Column(db.String(20), nullable=False)  # customerReviewType: accent wall or merchandise
    customer_review_text = db.Column(db.String(1000),
                                     nullable=True)  # customerReviewText: the optional written review (empty if the customer only gave a rating)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer_record.customer_id'), nullable=False)  # customerID (FK)

    # customer_review_text=None makes the written review optional, so a review can be saved with only a rating
    def __init__(self, customer_review_rating, customer_review_date, customer_review_type, customer_id,
                 customer_review_text=None):
        self.customer_review_rating = customer_review_rating
        self.customer_review_date = customer_review_date
        self.customer_review_type = customer_review_type
        self.customer_review_text = customer_review_text
        self.customer_id = customer_id

    def __repr__(self):
        return f"{self.customer_review_rating} stars"


# ChatbotKnowledgeBase: one owner-approved answer the chatbot may use (maintained on /company-info)
# Cardinality (ERD): one entry -> zero or many ChatbotRecords
class ChatbotKnowledgeBase(db.Model):
    __tablename__ = "chatbot_knowledge_base"

    chatbot_knowledge_base_id = db.Column(db.Integer, primary_key=True)  # chatbotKnowledgeBaseID (PK)
    chatbot_knowledge_topic = db.Column(db.String(50), nullable=False)  # chatbotKnowledgeTopic
    chatbot_knowledge_question = db.Column(db.String(200), nullable=False)  # chatbotKnowledgeQuestion
    chatbot_knowledge_answer_text = db.Column(db.String(1000), nullable=False)  # chatbotKnowledgeAnswerText
    chatbot_knowledge_type = db.Column(db.String(20),
                                       nullable=False)  # chatbotKnowledgeType: accent wall, merchandise, or company info (the business details on /company-info)
    chatbot_knowledge_last_updated = db.Column(db.DateTime, nullable=False)  # chatbotKnowledgeLastUpdated

    def __init__(self, chatbot_knowledge_topic, chatbot_knowledge_question, chatbot_knowledge_answer_text,
                 chatbot_knowledge_type, chatbot_knowledge_last_updated):
        self.chatbot_knowledge_topic = chatbot_knowledge_topic
        self.chatbot_knowledge_question = chatbot_knowledge_question
        self.chatbot_knowledge_answer_text = chatbot_knowledge_answer_text
        self.chatbot_knowledge_type = chatbot_knowledge_type
        self.chatbot_knowledge_last_updated = chatbot_knowledge_last_updated

    def __repr__(self):
        return f"{self.chatbot_knowledge_question}"


# ChatbotRecord: one chatbot question and answer
# Cardinality (ERD): zero or one customer (visitors can chat without an account) and zero or one knowledge base entry
class ChatbotRecord(db.Model):
    __tablename__ = "chatbot_record"

    chatbot_record_id = db.Column(db.Integer, primary_key=True)  # chatbotRecordID (PK)
    chatbot_record_inquiry_text = db.Column(db.String(1000),
                                            nullable=False)  # chatbotRecordInquiryText: the visitor's question
    chatbot_record_response_text = db.Column(db.String(1000),
                                             nullable=False)  # chatbotRecordResponseText: the chatbot's answer
    chatbot_record_date = db.Column(db.DateTime, nullable=False)  # chatbotRecordDate
    chatbot_record_type = db.Column(db.String(20), nullable=False)  # chatbotRecordType: accent wall or merchandise
    customer_id = db.Column(db.Integer, db.ForeignKey('customer_record.customer_id'),
                            nullable=True)  # customerID (FK): nullable=True matches "zero or one"
    chatbot_knowledge_base_id = db.Column(db.Integer, db.ForeignKey('chatbot_knowledge_base.chatbot_knowledge_base_id'),
                                          nullable=True)  # chatbotKnowledgeBaseID (FK): nullable=True matches "zero or one"

    def __init__(self, chatbot_record_inquiry_text, chatbot_record_response_text, chatbot_record_date,
                 chatbot_record_type, customer_id, chatbot_knowledge_base_id):
        self.chatbot_record_inquiry_text = chatbot_record_inquiry_text
        self.chatbot_record_response_text = chatbot_record_response_text
        self.chatbot_record_date = chatbot_record_date
        self.chatbot_record_type = chatbot_record_type
        self.customer_id = customer_id
        self.chatbot_knowledge_base_id = chatbot_knowledge_base_id

    def __repr__(self):
        return f"{self.chatbot_record_inquiry_text}"


# User: login account for the one shared login page (Module 10 sample; not an ERD entity, required by Flask-Login)
class User(UserMixin, db.Model):
    __tablename__ = "user"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    first_name = db.Column(db.String(30))
    last_name = db.Column(db.String(50))
    email = db.Column(db.String(100), unique=True)  # for customers, matches customer_email in CustomerRecord
    password = db.Column(db.String(100))  # hashed password checked at login
    role = db.Column(db.String(
        20))  # OWNER, EMPLOYEE, or CUSTOMER: decides which page the user lands on and what @role_required allows
    # Added to the web implementation (not in the ERD): the last time this user opened the Notifications box on
    # Merchandise Orders; notifications that happened after this time count as "new" for them (empty = never opened)
    order_notifications_seen_date = db.Column(db.DateTime, nullable=True)
    # Same idea for the Notifications box on the Quote Dashboard
    quote_notifications_seen_date = db.Column(db.DateTime, nullable=True)

    def __init__(self, username, first_name, last_name, email, password, role='CUSTOMER'):
        self.username = username
        self.first_name = first_name
        self.last_name = last_name
        self.email = email
        self.password = password
        self.role = role
        self.order_notifications_seen_date = None  # starts empty, so every notification is new the first time
        self.quote_notifications_seen_date = None

    # Function for flask_login manager to provider a user ID to know who is logged in
    def get_id(self):
        return (self.user_id)

    def __repr__(self):
        return f"{self.first_name} {self.last_name} ({self.username})"
