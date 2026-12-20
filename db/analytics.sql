WITH district_stats AS (
    SELECT 
        d.district_name AS district,
        COUNT(DISTINCT l.listing_id) AS total_listings,
        COUNT(b.booking_id) FILTER (WHERE b.status IN ('Confirmed', 'Completed')) AS successful_bookings,
        COALESCE(SUM(b.check_out - b.check_in) FILTER (WHERE b.status IN ('Confirmed', 'Completed')), 0) AS booked_nights,
        COALESCE(SUM(b.total_price) FILTER (WHERE b.status IN ('Confirmed', 'Completed')), 0) AS total_revenue
    FROM districts d
    JOIN neighborhoods n ON n.district_id = d.district_id
    JOIN listings l ON n.neighborhood_id = l.neighborhood_id
    LEFT JOIN bookings b ON l.listing_id = b.listing_id
        AND b.check_in >= DATE '2026-01-01' AND b.check_in < DATE '2027-01-01'
    GROUP BY d.district_name
)
SELECT 
    district,
    total_listings,
    successful_bookings,
    total_revenue,
    ROUND(total_revenue / NULLIF(booked_nights, 0), 2) AS adr,
    ROUND(total_revenue / NULLIF(total_listings * 365, 0), 2) AS revpar,
    ROUND(total_revenue * 100.0 / NULLIF(SUM(total_revenue) OVER (), 0), 2) AS revenue_share_pct
FROM district_stats
ORDER BY total_revenue DESC;

WITH listing_revenue AS (
    SELECT 
        l.listing_id,
        l.name,
        d.district_name AS district,
        n.neighbourhood_name AS neighborhood,
        pt.type_name AS room_type,
        l.price AS base_price,
        COALESCE(SUM(b.total_price), 0) AS earned_revenue,
        DENSE_RANK() OVER (
            PARTITION BY d.district_name 
            ORDER BY COALESCE(SUM(b.total_price), 0) DESC
        ) AS rank_in_district
    FROM listings l
    JOIN neighborhoods n ON l.neighborhood_id = n.neighborhood_id
    JOIN districts d ON n.district_id = d.district_id
    JOIN property_types pt ON l.type_id = pt.type_id
    LEFT JOIN bookings b ON l.listing_id = b.listing_id AND b.status IN ('Confirmed', 'Completed')
    GROUP BY l.listing_id, l.name, d.district_name, n.neighbourhood_name, pt.type_name, l.price
)
SELECT district, rank_in_district, listing_id, name, neighborhood, room_type, base_price, earned_revenue
FROM listing_revenue
WHERE rank_in_district <= 3
ORDER BY district, rank_in_district;

WITH monthly_sales AS (
    SELECT 
        DATE_TRUNC('month', check_in)::DATE AS booking_month,
        COUNT(booking_id) AS bookings_count,
        SUM(total_price) AS monthly_revenue
    FROM bookings
    WHERE status IN ('Confirmed', 'Completed')
    GROUP BY DATE_TRUNC('month', check_in)
)
SELECT 
    booking_month,
    bookings_count,
    monthly_revenue,
    SUM(monthly_revenue) OVER (ORDER BY booking_month) AS cumulative_revenue
FROM monthly_sales
ORDER BY booking_month;
