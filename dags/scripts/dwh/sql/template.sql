-- Check if the table exists
SELECT COUNT(*) INTO @table_exists
FROM information_schema.tables
WHERE table_schema = 'PabblDWH'
  AND table_name = 'TABLE_NAME';

-- Truncate if exists and Create if not exists
SET @final_sql := IF(
    @table_exists > 0,
    'TRUNCATE TABLE PabblDWH.TABLE_NAME;',
    'CREATE TABLE `TABLE_NAME` xxx;
'
);

-- Prepare and execute the dynamic statement
PREPARE stmt FROM @final_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Insert data into the table
INSERT INTO PabblDWH.TABLE_NAME xxx
