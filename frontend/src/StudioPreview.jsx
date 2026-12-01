import { Check, FileText, Paperclip, Sparkles } from 'lucide-react';
import './studio-preview.css';

export default function StudioPreview() {
  return <div className="studio-demo">
    <div className="studio-source"><Paperclip size={15}/><span>작성 자료</span><strong>시범 운영 회의 메모.docx</strong></div>
    <div className="studio-dialogue">
      <p className="studio-prompt">회의 메모를 페이지로 정리해 줘.</p>
      <p className="studio-reply"><Sparkles size={15}/><b>Agent</b> 결정 사항과 후속 작업을 정리했어요.</p>
    </div>
    <div className="studio-paper">
      <div className="studio-space"><FileText size={13}/> 팀 스페이스 › 주간 회의</div>
      <h3>시범 운영 회의록</h3>
      <div className="studio-paragraph"><strong>결정 사항</strong><p>다음 주부터 조립 1라인에서 시범 운영을 시작합니다.</p></div>
      <div className="studio-task-table"><strong>후속 작업</strong>
        <table><thead><tr><th>작업</th><th>담당</th></tr></thead>
          <tbody><tr><td>점검표 작성</td><td>생산팀</td></tr>
          <tr><td>테스트 일정 공유</td><td>품질팀</td></tr></tbody></table>
      </div>
    </div>
    <div className="studio-revision"><span>담당자별 작업을 표로 바꿔 줘.</span><b><Check size={13}/>수정 반영</b></div>
  </div>;
}
