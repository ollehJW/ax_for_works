import { BookOpen, Search } from 'lucide-react';
import './research-preview.css';

export default function ResearchPreview() {
  return <div className="research-demo">
    <div className="demo-heading"><span>RESEARCH EXPLORER</span><h3>배터리 냉각판을 연구한다면</h3></div>
    <div className="demo-search"><Search size={16}/><strong>battery cold plate</strong><span>논문 검색</span></div>
    <div className="rd-report demo-reveal"><small><BookOpen size={14}/> 한글 요약 리포트 예시</small>
      <h4>냉각 유로에 따른 열관리 성능</h4>
      <dl><dt>설계 변수</dt><dd>유로 형상 · 냉각수 유량</dd><dt>비교 지표</dt><dd>셀 간 온도 차이 · 압력 손실</dd></dl>
    </div>
    <div className="rd-gazette demo-reveal"><img src="/wiaresearch/patent-drawings/cold-plate.webp" alt="냉각판의 유로와 결합 구조를 보여주는 예시 도면"/>
      <div><small>특허 동향 센싱</small><h4>차량 공조·통합 열관리</h4><p>공개 특허에서 유로의 배치와 청구항을 확인합니다.</p></div>
    </div>
  </div>;
}
