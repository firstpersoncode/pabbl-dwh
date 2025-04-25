-- Check if the table exists
SELECT COUNT(*) INTO @table_exists
FROM information_schema.tables
WHERE table_schema = 'PabblDWH'
  AND table_name = 'L_DIM_User';

-- Truncate if exists and Create if not exists
SET @final_sql := IF(
    @table_exists > 0,
    'TRUNCATE TABLE PabblDWH.L_DIM_User;',
    'CREATE TABLE `L_DIM_User` (
        `userId` int(11) NOT NULL,
        `wallet` int(11) DEFAULT NULL,
        `userKey` int(11) DEFAULT NULL,
        `statusId` int(11) DEFAULT NULL COMMENT \'1=Created, 2=Verified, 3=Active, 4=Not Swiping; 5=Absent; 6=Terminated; 7=Blocked; 8=Suspended\',
        `partnerName` varchar(63) DEFAULT NULL,
        `departmentName` varchar(63) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
        `appsFlyerId` varchar(63) DEFAULT NULL,
        `sdkId` int(11) DEFAULT NULL,
        `advertisingId` varchar(63) DEFAULT NULL,
        `registrationDate` timestamp(3) NULL DEFAULT NULL,
        `nickName` varchar(50) DEFAULT NULL,
        `lastSwipeDate` timestamp(3) NULL DEFAULT NULL,
        `lastStatusDate` timestamp(3) NULL DEFAULT NULL,
        `lastSeen` timestamp(3) NULL DEFAULT NULL,
        `lastMomentsPost` timestamp(3) NULL DEFAULT NULL,
        `gender` varchar(7) CHARACTER SET utf8mb4 NOT NULL DEFAULT '',
        `fireBaseKey` varchar(511) DEFAULT NULL,
        `events` bigint(20) DEFAULT NULL,
        `email` varchar(255) DEFAULT NULL,
        `consentMap` int(11) DEFAULT NULL,
        `committedPointsDate` date DEFAULT NULL,
        `comments` varchar(2047) DEFAULT NULL,
        `codeChallenge` varchar(127) DEFAULT NULL,
        `birthDate` date DEFAULT NULL,
        `authenticated` int(11) DEFAULT NULL,
        `appVersion` int(11) DEFAULT NULL,
        `appLocale` varchar(31) DEFAULT NULL,
        `androidApi` int(11) DEFAULT NULL,
        `lastUpdatedAt` timestamp(3) NULL DEFAULT NULL,
        KEY `idx_userId` (`userId`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8;
'
);

-- Prepare and execute the dynamic statement
PREPARE stmt FROM @final_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Insert data into the table
INSERT INTO PabblDWH.L_DIM_User
SELECT
    lspu.id AS userId,
	lspu.wallet,
    lspu.userKey,
    lspu.statusId,
    lspp.title AS partnerName,
    lspd.title AS departmentName,
    lspu.appsFlyerId,
    lspu.sdkId,
    lspu.advertisingId,
    lspu.registrationDate,
    lspu.nickName,
    lspu.lastSwipeDate,
    lspu.lastStatusDate,
    lspu.lastSeen,
    lspu.lastMomentsPost,
    CASE lspu.gender
        WHEN 0 THEN 'Female'
        WHEN 1 THEN 'Male'
        ELSE 'Unknown'
    END AS gender,
    lspu.fireBaseKey,
    lspu.events,
    lspu.email,
    lspu.consentMap,
    lspu.committedPointsDate,
    lspu.comments,
    lspu.codeChallenge,
    lspu.birthDate,
    lspu.authenticated,
    lspu.appVersion,
    lspu.appLocale,
    lspu.androidApi,
    lspu._timestamp AS lastUpdatedAt
FROM L_STG_P_Users lspu
LEFT JOIN L_STG_P_Partners lspp ON lspu.partnerId = lspp.id
LEFT JOIN L_STG_P_Departments lspd ON lspu.departmentId = lspd.id
;