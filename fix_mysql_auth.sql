-- =====================================================
-- FIX MYSQL AUTHENTICATION FOR DATA LOADER
-- =====================================================

-- This script fixes the MySQL authentication plugin issue
-- Run this in MySQL Workbench before using data_loader.py

USE vaccination_db;

-- Option 1: Update root user to use mysql_native_password
-- WARNING: This changes your root password authentication method
ALTER USER 'root' @'localhost' IDENTIFIED
WITH
    mysql_native_password BY 'disha';

FLUSH PRIVILEGES;

-- Option 2: Create a new user specifically for the data loader
-- (Recommended - doesn't affect root user)
CREATE USER IF NOT EXISTS 'vaccine_loader' @'localhost' IDENTIFIED
WITH
    mysql_native_password BY 'disha';

GRANT ALL PRIVILEGES ON vaccination_db.* TO 'vaccine_loader' @'localhost';

FLUSH PRIVILEGES;

-- After running this, update your .env file:
-- Either use root with the updated authentication:
--   DB_USER=root
--   DB_PASSWORD=your_password_here
--
-- OR use the new vaccine_loader user:
--   DB_USER=vaccine_loader
--   DB_PASSWORD=your_password_here

-- Verify the auth plugin:
SELECT user, host, plugin
FROM mysql.user
WHERE
    user IN ('root', 'vaccine_loader');