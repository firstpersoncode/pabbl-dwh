CREATE TABLE PabblDWH.L_DIM_User_tmp AS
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

DROP TABLE IF EXISTS PabblDWH.L_DIM_User
;

ALTER TABLE PabblDWH.L_DIM_User_tmp RENAME TO L_DIM_User
;

ALTER TABLE PabblDWH.L_DIM_User
ADD INDEX idx_userId (userId)
;