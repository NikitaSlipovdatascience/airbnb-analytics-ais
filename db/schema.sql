DROP TABLE IF EXISTS booking_history CASCADE;
DROP TABLE IF EXISTS bookings CASCADE;
DROP TABLE IF EXISTS listing_amenities CASCADE;
DROP TABLE IF EXISTS amenities CASCADE;
DROP TABLE IF EXISTS listings CASCADE;
DROP TABLE IF EXISTS guests CASCADE;
DROP TABLE IF EXISTS property_types CASCADE;
DROP TABLE IF EXISTS neighborhoods CASCADE;
DROP TABLE IF EXISTS districts CASCADE;
DROP TABLE IF EXISTS hosts CASCADE;

CREATE TABLE hosts (
    host_id BIGINT PRIMARY KEY,
    host_name VARCHAR(150) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE districts (
    district_id SERIAL PRIMARY KEY,
    district_name VARCHAR(100) UNIQUE NOT NULL
);

CREATE TABLE neighborhoods (
    neighborhood_id SERIAL PRIMARY KEY,
    neighbourhood_name VARCHAR(100) UNIQUE NOT NULL,
    district_id INT NOT NULL REFERENCES districts(district_id)
);

CREATE TABLE property_types (
    type_id SERIAL PRIMARY KEY,
    type_name VARCHAR(50) UNIQUE NOT NULL
);

CREATE TABLE amenities (
    amenity_id SERIAL PRIMARY KEY,
    amenity_name VARCHAR(100) UNIQUE NOT NULL
);

CREATE TABLE listings (
    listing_id BIGINT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    host_id BIGINT NOT NULL REFERENCES hosts(host_id) ON DELETE CASCADE,
    neighborhood_id INT NOT NULL REFERENCES neighborhoods(neighborhood_id),
    type_id INT NOT NULL REFERENCES property_types(type_id),
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    price DECIMAL(10, 2) NOT NULL CHECK (price > 0),
    minimum_nights INT NOT NULL DEFAULT 1 CHECK (minimum_nights >= 1),
    number_of_reviews INT DEFAULT 0,
    last_review DATE,
    reviews_per_month DECIMAL(5, 2) DEFAULT 0.0,
    availability_365 INT DEFAULT 365 CHECK (availability_365 BETWEEN 0 AND 365)
);

CREATE TABLE listing_amenities (
    listing_id BIGINT REFERENCES listings(listing_id) ON DELETE CASCADE,
    amenity_id INT REFERENCES amenities(amenity_id) ON DELETE CASCADE,
    PRIMARY KEY (listing_id, amenity_id)
);

CREATE TABLE guests (
    guest_id SERIAL PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    phone VARCHAR(30),
    registered_at DATE DEFAULT CURRENT_DATE
);

CREATE TABLE bookings (
    booking_id SERIAL PRIMARY KEY,
    listing_id BIGINT NOT NULL REFERENCES listings(listing_id) ON DELETE CASCADE,
    guest_id INT NOT NULL REFERENCES guests(guest_id) ON DELETE CASCADE,
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    total_price DECIMAL(10, 2) NOT NULL CHECK (total_price >= 0),
    status VARCHAR(30) NOT NULL DEFAULT 'Confirmed' 
        CHECK (status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
    discount_applied BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (check_out > check_in)
);

CREATE TABLE booking_history (
    history_id SERIAL PRIMARY KEY,
    booking_id INT NOT NULL REFERENCES bookings(booking_id) ON DELETE CASCADE,
    old_status VARCHAR(30),
    new_status VARCHAR(30) NOT NULL,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    comment TEXT
);

CREATE INDEX idx_listings_price ON listings(price);
CREATE INDEX idx_listings_neighborhood ON listings(neighborhood_id);
CREATE INDEX idx_bookings_dates ON bookings(check_in, check_out);
CREATE INDEX idx_bookings_listing ON bookings(listing_id);

CREATE OR REPLACE FUNCTION log_booking_status_change()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO booking_history (booking_id, old_status, new_status, comment)
        VALUES (NEW.booking_id, NULL, NEW.status, 'Создание нового бронирования');
    ELSIF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status THEN
        INSERT INTO booking_history (booking_id, old_status, new_status, comment)
        VALUES (NEW.booking_id, OLD.status, NEW.status, 'Изменение статуса бронирования');
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_booking_audit
AFTER INSERT OR UPDATE ON bookings
FOR EACH ROW
EXECUTE FUNCTION log_booking_status_change();
