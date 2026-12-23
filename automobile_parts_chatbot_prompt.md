# PROJECT: Automobile Spare Parts Smart Chatbot & Business Management System

## 1. Project Objective

Act as a Senior Full-Stack Developer, AI Engineer and Software
Architect.

Build a complete, production-oriented web application for an automobile
spare parts business.

The business receives many phone calls from customers asking about:

-   Spare part prices.
-   Product availability.
-   Vehicle compatibility.
-   Product details.
-   Order placement.
-   Order status.

Currently, staff manually answer these enquiries, which consumes time
and creates unnecessary workload.

Develop a smart web-based chatbot that automates customer enquiries and
helps the business manage products, inventory and orders from a
centralized Admin Dashboard.

**Important:** Do not use WhatsApp Business API or WhatsApp Messenger
integration. This must be an independent website-based chatbot.

## 2. Technology Stack

### Frontend

-   React.js
-   Vite
-   Tailwind CSS
-   Axios
-   React Router

### Backend

-   Python
-   FastAPI
-   SQLAlchemy
-   Pydantic
-   REST APIs

### Database

-   PostgreSQL
-   Use SQLite only for local development if necessary.

### Chatbot Intelligence

-   Python-based intent detection.
-   Natural language processing.
-   Fuzzy product search.
-   Optional LLM integration for understanding natural language.
-   Database-driven responses.

Important: Product prices, stock and availability must ALWAYS come from
the database. Never allow an AI model to invent product prices or stock.

## 3. User Roles

Create two different interfaces.

### A. Customer Interface

Customers should be able to:

-   Open the website without registration.
-   Interact with a chatbot.
-   Search spare parts.
-   Check prices.
-   Check stock availability.
-   Check vehicle compatibility.
-   Add products to an order.
-   Submit an order request.
-   Track order status using order ID and mobile number.

### B. Admin Interface

Admin should have a secure login and access to:

-   Dashboard.
-   Product management.
-   Inventory management.
-   Customer management.
-   Order management.
-   Enquiry management.
-   Reports and analytics.

## 4. Customer Chatbot -- Core Functionality

Design a modern conversational chatbot interface.

The chatbot should understand messages such as:

-   Splendor ka clutch plate kitne ka hai?
-   Honda Activa 6G ka brake shoe chahiye.
-   Hero Splendor ke engine oil ka price?
-   Mere paas Pulsar 150 hai, iska air filter available hai?
-   10 pieces chahiye.
-   Order place karna hai.
-   Mera order kahan tak pahuncha?

### Chatbot workflow

STEP 1: Customer opens the website.

STEP 2: Customer starts a conversation.

STEP 3: Chatbot asks what product the customer needs if the request is
unclear.

STEP 4: Identify:

-   Product name.
-   Part number.
-   Vehicle company.
-   Vehicle model.
-   Quantity.

STEP 5: Search the database.

STEP 6: Display matching products with:

-   Product name.
-   Part number.
-   Vehicle compatibility.
-   Current price.
-   Available stock.
-   Product image, if available.

STEP 7: If multiple products match, show options and ask the customer to
select one.

STEP 8: Ask whether the customer wants to place an order.

STEP 9: Collect:

-   Customer name.
-   Mobile number.
-   Delivery address or pickup preference.
-   Product quantity.

STEP 10: Check stock and create an order.

STEP 11: Generate a unique order ID.

STEP 12: Display order confirmation.

## 5. Product Search Engine

Implement intelligent product search.

Customers should be able to search using:

1.  Product name.
2.  Part number.
3.  Vehicle company.
4.  Vehicle model.
5.  Product category.
6.  Natural language questions.

Example:

Customer: "Splendor Plus ka brake shoe chahiye."

The system should search products matching:

-   Vehicle: Hero Splendor Plus.
-   Category: Brake Shoe.

If no exact match is found, suggest similar products without claiming
compatibility unless it is verified in the database.

## 6. Dynamic Database Management

This is one of the most important requirements.

Product prices and stock change regularly.

Build a dynamic database system where the admin can update product
information at any time.

Product fields:

-   Product ID.
-   Product Name.
-   Part Number.
-   Brand.
-   Category.
-   Vehicle Company.
-   Vehicle Model.
-   Compatibility details.
-   Purchase Price (admin only).
-   Selling Price.
-   Available Stock.
-   Minimum Stock Alert.
-   Product Description.
-   Product Image.
-   Last Updated Date.

Implement:

-   Add product.
-   Edit product.
-   Delete or deactivate product.
-   Update price.
-   Update stock.
-   Search and filter products.
-   Bulk upload through Excel/CSV.
-   Download product report.

The chatbot must fetch the latest information from the database for
every new enquiry.

Do not hardcode sample prices in chatbot responses.

## 7. Admin Dashboard

Create a professional, responsive Admin Dashboard.

### Dashboard overview

Display:

-   Total Products.
-   Total Inventory.
-   Low Stock Products.
-   Total Customers.
-   New Enquiries.
-   Pending Orders.
-   Completed Orders.
-   Total Sales.

### Product Management

Admin can:

-   Add new products.
-   Edit product information.
-   Update price.
-   Update stock.
-   Upload Excel/CSV.
-   Search products.
-   Filter products by category and brand.

### Order Management

Display orders in a table.

Order statuses:

-   New.
-   Confirmed.
-   Processing.
-   Packed.
-   Dispatched.
-   Delivered.
-   Cancelled.

Admin can update order status.

### Customer Management

Display:

-   Customer name.
-   Mobile number.
-   Total orders.
-   Previous order history.

## 8. Order Management Workflow

Customer selects a product.

Chatbot asks for quantity.

System checks stock.

Customer provides contact and delivery information.

System creates an order with a unique ID.

Admin sees the order in the dashboard.

Admin confirms or rejects the order.

When an order is confirmed, reserve or deduct stock using a database
transaction to prevent overselling.

Store the product price at the time of ordering so later price changes
do not alter an existing order.

Customer can track the order using the order ID.

## 9. Database Design

Create normalized database tables:

1.  users
2.  products
3.  categories
4.  vehicle_compatibility
5.  inventory
6.  customers
7.  conversations
8.  chat_messages
9.  orders
10. order_items
11. order_status_history

Create proper foreign keys, indexes, constraints and relationships.

## 10. UI/UX Design

Create a modern and professional interface.

### Customer website

-   Clean landing page.
-   Business name and branding.
-   Search bar.
-   Product categories.
-   Product listing.
-   Floating chatbot button.
-   Chat window with message bubbles.
-   Product cards inside chat.
-   Add to order functionality.
-   Order tracking page.

### Admin dashboard

-   Sidebar navigation.
-   Dashboard analytics.
-   Product table.
-   Inventory management.
-   Order table.
-   Customer management.
-   Search and filters.
-   Responsive design.

Use a professional automotive-themed design with a clean layout,
readable typography and intuitive navigation.

## 11. Security and Reliability

Implement:

-   Secure admin authentication.
-   Password hashing.
-   Role-based access control.
-   Input validation.
-   API error handling.
-   SQL injection protection.
-   Rate limiting.
-   Secure environment variables.
-   Database transaction management.
-   Logging and audit history.

Never expose admin-only information, purchase prices or customer
personal information to public chatbot users.

## 12. Testing

Test these real-world scenarios:

1.  Customer searches for a product by name.
2.  Customer searches by part number.
3.  Customer searches by vehicle model.
4.  Customer enters an incomplete product name.
5.  Customer searches for an unavailable product.
6.  Admin updates a product price.
7.  Customer immediately receives the updated price.
8.  Admin updates stock.
9.  Customer attempts to order more than available stock.
10. Customer places an order successfully.
11. Admin updates order status.
12. Customer tracks the order.

## 13. Development Instructions

Develop the application in phases.

Phase 1: Backend, database and product APIs.

Phase 2: Customer website and chatbot interface.

Phase 3: Chatbot intelligence and product search.

Phase 4: Admin Dashboard and inventory management.

Phase 5: Order creation and order tracking.

Phase 6: Testing, validation and deployment.

Do not just provide a theoretical architecture or code snippets.

Generate the complete working source code with proper folder structure.

For every file:

-   Create the complete implementation.
-   Explain its purpose.
-   Provide installation commands.
-   Provide environment variable configuration.
-   Provide database setup instructions.
-   Provide run commands.
-   Provide API documentation.
-   Provide test cases.

Use clean, modular and maintainable code.

If an external API key is required, make it optional where possible and
provide a working local alternative.

Do not skip files or leave placeholder functions for core functionality.

Start by creating the project structure and implementing Phase 1. Verify
that the application runs before moving to the next phase.
