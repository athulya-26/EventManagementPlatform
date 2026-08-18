# Event Management Platform

A comprehensive, role-based Django web application designed to streamline event ticketing, check-ins, and user engagement. This platform features dynamic QR code ticketing, a live check-in scanner, automated event lifecycle management, and a custom interactive FAQ chatbot.

###  Admin Capabilities
* **Complete Event Lifecycle Management:** Create, edit, and delete events. Assign categories, venues, and set statuses.
* **Live Door Scanner:** Scan participant QR code tickets at the door to instantly mark them as "Already Used."
* **Advanced Analytics:** View real-time participant counts and wishlist additions directly on the event list.
* **The "Most Liked" Tag:** The system automatically calculates and highlights the most popular upcoming event based on user wishlists.
* **Manual Member Management:** Manually assign tickets or view global registration lists.

###  Participant Capabilities
* **Digital Ticketing:** One-click registration generates a secure, unique QR code digital pass.
* **Dynamic Ticket Statuses:** Tickets automatically update to "Valid," "Already Used," or "Expired" based on scanning and event dates.
* **Interactive Wishlist:** Save upcoming events for later. 
* **Automated Notifications:** Receive alerts for events happening Today/Tomorrow, or if an admin cancels a registered event.

###  System Automation & Tech
* **Automated Database Cleanup:** The system automatically deletes wishlists and registrations for events once they are marked as "Completed."
* **Custom FAQ Chatbot:** Built-in asynchronous JavaScript/Django API chatbot that assists users with system navigation, ticketing, and admin tools.
* **Role-Based Access Control (RBAC):** Strict security routing kicking non-admins out of staff pages.
* **Responsive UI:** Fully responsive tables and dashboards built with Bootstrap 5.

##  Tech Stack

* **Backend:** Python, Django
* **Frontend:** HTML5, CSS3, JavaScript (Vanilla), Bootstrap 5
* **Database:** SQLite (Default for development)
* **Libraries:** `qrcode` (for ticket generation)
