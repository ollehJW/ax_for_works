# 서비스 GIF 썸네일

8개 서비스의 핵심 기능을 표현한 모션 그래픽입니다. 실제 사용자 데이터가 아닌 설명용 예시입니다.

- 크기: 800 × 450 (16:9)
- 길이: 파일별 8초, 무한 반복
- 프레임 간격: 80ms (정적인 구간은 GIF 최적화로 합쳐질 수 있음)
- `index.html`: 8개 GIF 동시 재생 미리보기
- `preview.jpg`: 전체 정지 이미지 미리보기
- `manifest.json`: 파일별 크기·재생시간·용량
- 원본 제작 코드: `source/render.py` (Python + Pillow, Noto Sans CJK 폰트 필요)

재생성: `python thumbnails/source/render.py`

운영 웹페이지 적용은 포함하지 않습니다.
