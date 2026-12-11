CREATE TABLE IF NOT EXISTS wiaresearch.patent_technology_areas (
    area_id integer PRIMARY KEY,
    name text NOT NULL UNIQUE,
    display_order integer NOT NULL UNIQUE,
    cpc_scope_note text NOT NULL
);

CREATE TABLE IF NOT EXISTS wiaresearch.patent_area_classifications (
    area_id integer NOT NULL REFERENCES wiaresearch.patent_technology_areas ON DELETE CASCADE,
    scheme text NOT NULL CHECK (scheme IN ('IPC', 'CPC')),
    code text NOT NULL,
    CHECK ((scheme = 'IPC' AND code ~ '^[A-H][0-9]{2}[A-Z]$')
        OR (scheme = 'CPC' AND code ~ '^[A-HY][0-9]{2}[A-Z]([0-9]+/[0-9]+)?$')),
    PRIMARY KEY (area_id, scheme, code)
);

-- Seed only newly installed areas so editing their mappings survives restarts.
WITH seed(area_id, name, ipc, cpc, note) AS (
    VALUES
        (1, '구동·등속조인트·액슬', 'B60B F16C F16D F16H F16J F16N', 'B60B35/00 F16D3/00 F16H', '커플링·기어는 차량 구동축 및 동력전달 적용 확인'),
        (2, '차량 공조·통합 열관리', 'B60H F04C F04D F16K F25B F28D F28F F28G', 'B60H1/00 B60L58/24 F25B F28D', '냉동 사이클·열교환기는 차량 적용 확인'),
        (3, '전동화·모터·전력변환', 'B60L H01M H02K H02M H02P', 'B60L H02K H02M H02P', '범용 전력변환은 차량·산업용 모터 적용 확인'),
        (4, '차량 동역학·주행제어', 'B60G B60K B60T B60W B62D F16F', 'B60G B60T B62D5/00 B60W', '현가·제동·조향·차체 자세 제어'),
        (5, '로봇·자율주행·관제', 'B25J G01C G01S G05D G08G', 'B25J B60W60/00 G05D1/00', '이동체 제어는 공장 이동로봇·무인운반차·도로 차량 중심'),
        (6, '자동물류·창고·주차', 'B62B B65D B65G B66C B66F E04H', 'B65G1/00 B65G47/00 E04H6/00', '자동 입출고·이송·기계식 주차'),
        (7, '스마트팩토리·생산설비', 'B23P B23Q B25B G05B', 'G05B19/418 B23Q B23P', '생산라인 제어·설비 연동·자동 조립'),
        (8, '정밀가공·기어·소재공정', 'B21D B21F B21K B22D B23B B23C B23F B23K B24B C21D C23C', 'B23F B24B B21K C21D', '기어·축·금속 부품의 가공·성형·열처리'),
        (9, '품질검사·시험·소음진동', 'G01B G01F G01H G01K G01L G01M G01N G01P G01R G10K', 'G01M13/00 G01H G01B G01N', '기계 부품·제조품의 시험과 검사'),
        (10, '머신비전·AI·디지털 트윈', 'G06F G06K G06N G06Q G06T G06V H04N H05K', 'G06V G06N G06F30/20', '제조 검사·설비·공정 적용 확인, digital twin 키워드 보완'),
        (11, '엔진·동력계', 'F01M F01N F01P F02B F02D F02F F02M F04B', 'F02B F02D F02F F01M F01P', '엔진 본체 및 제어·윤활·냉각 계통')
), added AS (
    INSERT INTO wiaresearch.patent_technology_areas (area_id, name, display_order, cpc_scope_note)
    SELECT area_id, name, area_id, note FROM seed
    ON CONFLICT (area_id) DO NOTHING
    RETURNING area_id
)
INSERT INTO wiaresearch.patent_area_classifications (area_id, scheme, code)
SELECT area_id, scheme, code
FROM seed JOIN added USING (area_id)
CROSS JOIN LATERAL (VALUES ('IPC', ipc), ('CPC', cpc)) AS mappings(scheme, codes)
CROSS JOIN LATERAL unnest(string_to_array(codes, ' ')) AS symbols(code);
