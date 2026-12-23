USE pharmacy_db;

DELIMITER //

CREATE TRIGGER before_sale_item
BEFORE INSERT ON Sale_Items
FOR EACH ROW
BEGIN
    IF (SELECT stock FROM Medicines
        WHERE medicine_id = NEW.medicine_id) < NEW.quantity THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Not enough stock';
    END IF;
END//

CREATE TRIGGER after_sale_item
AFTER INSERT ON Sale_Items
FOR EACH ROW
BEGIN
    UPDATE Medicines
    SET stock = stock - NEW.quantity
    WHERE medicine_id = NEW.medicine_id;
END//

DELIMITER ;
