-- =====================================================
-- ALTERNATIVE FIX: Update Root User Authentication
-- =====================================================
-- Run this if the vaccine_loader user approach didn't work

USE vaccination_db;

-- Update root user to use mysql_native_password authentication
ALTER USER 'root' @'localhost' IDENTIFIED
WITH
    mysql_native_password BY 'disha';

FLUSH PRIVILEGES;

-- Verify it worked
SELECT user, host, plugin FROM mysql.user WHERE user = 'root';

-- After running this, your .env should use:
-- DB_USER=root
-- DB_PASSWORD=disha