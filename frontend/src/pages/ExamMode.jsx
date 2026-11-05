import { useParams } from 'react-router-dom';
import { api } from '../api.js';
import Breadcrumbs from '../components/Breadcrumbs.jsx';
import ExamResult from '../components/exam/ExamResult.jsx';
import ExamRunning from '../components/exam/ExamRunning.jsx';
import ExamSetup from '../components/exam/ExamSetup.jsx';
import SelfCheck from '../components/exam/SelfCheck.jsx';
import Status from '../components/Status.jsx';
import useExamSession from '../hooks/useExamSession.js';
import useFetch from '../hooks/useFetch.js';

function ExamModePage({ providerSlug, examSlug }) {
  const exam = useFetch(() => api.exam(examSlug, { verifiedOnly: true }), [examSlug]);
  const flow = useExamSession(examSlug);
  const { session, phase } = flow;
  const examUrl = `/${providerSlug}/${examSlug}`;

  if (phase === 'running' || phase === 'overview') {
    return <ExamRunning session={session} now={flow.now} actions={flow} />;
  }
  if (phase === 'selfcheck') {
    return (
      <SelfCheck
        questions={session.questions}
        grades={session.selfGrades}
        onGrade={(number, value) => flow.update({ selfGrades: { ...session.selfGrades, [number]: value } })}
        onDone={() => flow.update({ phase: 'result' })}
      />
    );
  }
  if (phase === 'result')
    return <ExamResult session={session} backUrl={examUrl} onRetry={flow.discard} attempt={flow.attempt} />;

  return (
    <>
      <Breadcrumbs providerSlug={providerSlug} examSlug={examSlug} examCode={exam.data?.code} current="exam" />
      <Status fetch={exam} />
      {exam.data && (
        <>
          <h1>Exam mode · {exam.data.code}</h1>
          {exam.data.status_counts.Verified === 0 ? (
            <p className="message">This exam has no verified questions yet.</p>
          ) : (
            <ExamSetup exam={exam.data} onStarted={flow.start} />
          )}
        </>
      )}
    </>
  );
}

export default function ExamMode() {
  const { providerSlug, examSlug } = useParams();
  return <ExamModePage key={examSlug} providerSlug={providerSlug} examSlug={examSlug} />;
}
