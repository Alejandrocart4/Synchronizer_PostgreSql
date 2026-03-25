USE pagila_slave;

DELIMITER $$

-- ======================
-- CUSTOMER
-- ======================

CREATE TRIGGER trg_customer_ai
AFTER INSERT ON customer
FOR EACH ROW
BEGIN
    INSERT INTO customer_log (operation_type, customer_id, payload)
    VALUES (
        'INSERT',
        NEW.customer_id,
        JSON_OBJECT(
            'customer_id', NEW.customer_id,
            'store_id', NEW.store_id,
            'first_name', NEW.first_name,
            'last_name', NEW.last_name,
            'email', NEW.email,
            'address_id', NEW.address_id,
            'active', NEW.active,
            'create_date', NEW.create_date,
            'last_update', NEW.last_update
        )
    );
END$$

CREATE TRIGGER trg_customer_au
AFTER UPDATE ON customer
FOR EACH ROW
BEGIN
    INSERT INTO customer_log (operation_type, customer_id, payload)
    VALUES (
        'UPDATE',
        NEW.customer_id,
        JSON_OBJECT(
            'old_customer_id', OLD.customer_id,
            'customer_id', NEW.customer_id,
            'store_id', NEW.store_id,
            'first_name', NEW.first_name,
            'last_name', NEW.last_name,
            'email', NEW.email,
            'address_id', NEW.address_id,
            'active', NEW.active,
            'create_date', NEW.create_date,
            'last_update', NEW.last_update
        )
    );
END$$

CREATE TRIGGER trg_customer_ad
AFTER DELETE ON customer
FOR EACH ROW
BEGIN
    INSERT INTO customer_log (operation_type, customer_id, payload)
    VALUES (
        'DELETE',
        OLD.customer_id,
        JSON_OBJECT('customer_id', OLD.customer_id)
    );
END$$

-- ======================
-- RENTAL
-- ======================

CREATE TRIGGER trg_rental_ai
AFTER INSERT ON rental
FOR EACH ROW
BEGIN
    INSERT INTO rental_log (operation_type, rental_id, payload)
    VALUES (
        'INSERT',
        NEW.rental_id,
        JSON_OBJECT(
            'rental_id', NEW.rental_id,
            'rental_date', NEW.rental_date,
            'inventory_id', NEW.inventory_id,
            'customer_id', NEW.customer_id,
            'return_date', NEW.return_date,
            'staff_id', NEW.staff_id,
            'last_update', NEW.last_update
        )
    );
END$$

CREATE TRIGGER trg_rental_au
AFTER UPDATE ON rental
FOR EACH ROW
BEGIN
    INSERT INTO rental_log (operation_type, rental_id, payload)
    VALUES (
        'UPDATE',
        NEW.rental_id,
        JSON_OBJECT(
            'old_rental_id', OLD.rental_id,
            'rental_id', NEW.rental_id
        )
    );
END$$

CREATE TRIGGER trg_rental_ad
AFTER DELETE ON rental
FOR EACH ROW
BEGIN
    INSERT INTO rental_log (operation_type, rental_id, payload)
    VALUES (
        'DELETE',
        OLD.rental_id,
        JSON_OBJECT('rental_id', OLD.rental_id)
    );
END$$

-- ======================
-- PAYMENT
-- ======================

CREATE TRIGGER trg_payment_ai
AFTER INSERT ON payment
FOR EACH ROW
BEGIN
    INSERT INTO payment_log (operation_type, payment_id, payload)
    VALUES (
        'INSERT',
        NEW.payment_id,
        JSON_OBJECT(
            'payment_id', NEW.payment_id,
            'customer_id', NEW.customer_id,
            'amount', NEW.amount
        )
    );
END$$

CREATE TRIGGER trg_payment_au
AFTER UPDATE ON payment
FOR EACH ROW
BEGIN
    INSERT INTO payment_log (operation_type, payment_id, payload)
    VALUES (
        'UPDATE',
        NEW.payment_id,
        JSON_OBJECT(
            'old_payment_id', OLD.payment_id,
            'payment_id', NEW.payment_id
        )
    );
END$$

CREATE TRIGGER trg_payment_ad
AFTER DELETE ON payment
FOR EACH ROW
BEGIN
    INSERT INTO payment_log (operation_type, payment_id, payload)
    VALUES (
        'DELETE',
        OLD.payment_id,
        JSON_OBJECT('payment_id', OLD.payment_id)
    );
END$$

DELIMITER ;