import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import ExamQuestion from '../components/exam/ExamQuestion.jsx';
import ExamResult from '../components/exam/ExamResult.jsx';
import ExamSetup from '../components/exam/ExamSetup.jsx';
import QuestionNav from '../components/exam/QuestionNav.jsx';
import SelfCheck from '../components/exam/SelfCheck.jsx';
import Status from '../components/Status.jsx';
import { formatClock, needsSelfCheck, remainingSeconds, scoreExam } from '../examMode.js';
import { clearSession, loadSession, saveSession } from '../examSession.js';
import { emptyResponse, isAnswered } from '../grading.js';
import useFetch from '../hooks/useFetch.js';

const LOW_TIME_SECONDS = 300;

export default function ExamMode() {
  const { providerSlug, examSlug } = useParams();
  const { user } = useAuth();
  const exam = useFetch(() => api.exam(examSlug, { verifiedOnly: true }), [examSlug]);
  const [session, setSession] = useState(() => loadSession(user.id, examSlug));
  const [now, setNow] = useState(Date.now());
  const isAttemptSaved = useRef(false);
  const phase = session?.phase;
  const examUrl = `/${providerSlug}/${examSlug}`;

  useEffect(() => {
    if (session && session.phase !== 'result') saveSession(user.id, examSlug, session);
    else clearSession(user.id, examSlug);
  }, [session]);

  function finish(reason) {
    setSession(current => {
      if (current.phase !== 'running') return current;
      return { ...current, phase: needsSelfCheck(current.questions) ? 'selfcheck' : 'result', finishedBy: reason, usedSeconds: current.limit - remainingSeconds(current.deadline) };
    });
  }

  useEffect(() => {
    if (phase !== 'running') return undefined;
    function tick() {
      setNow(Date.now());
      if (remainingSeconds(session.deadline) === 0) finish('time_up');
    }
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [phase]);

  useEffect(() => {
    if (phase !== 'result' || isAttemptSaved.current) return;
    isAttemptSaved.current = true;
    if (!user.preferences.track_progress) return;
    const score = scoreExam(session.questions, session.responses, session.selfGrades);
    api.saveAttempt(examSlug, {
      points: score.points, max_points: score.max, questions: session.questions.length,
      time_limit: session.limit, time_used: session.usedSeconds, finished_by: session.finishedBy,
    }).catch(error => console.error('The attempt was not saved', error));
  }, [phase]);

  const update = patch => setSession(current => ({ ...current, ...patch }));
  const answer = (question, next) => setSession(current => ({ ...current, responses: { ...current.responses, [question.number]: next } }));

  function start(response, limit) {
    isAttemptSaved.current = false;
    setSession({
      phase: 'running', questions: response.questions, responses: {}, selfGrades: {}, index: 0,
      deadline: Date.now() + limit * 1000, limit, passPercent: response.pass_percent,
    });
  }

  function requestFinish() {
    const open = session.questions.filter(question => question.type !== 'answer_reveal' && !isAnswered(question, session.responses[question.number] ?? emptyResponse(question))).length;
    if (window.confirm(open ? `${open} question${open === 1 ? ' is' : 's are'} unanswered and will count as zero. Finish the exam?` : 'Finish the exam?')) finish('submitted');
  }

  function abandon() {
    if (window.confirm('Abandon this exam? Nothing is saved.')) setSession(null);
  }

  const breadcrumbs = (
    <nav className="breadcrumbs">
      <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / <Link to={examUrl}>{exam.data?.code ?? examSlug}</Link> / exam
    </nav>
  );

  if (phase === 'running') {
    const remaining = remainingSeconds(session.deadline, now);
    const question = session.questions[session.index];
    const answered = session.questions.filter(item => item.type !== 'answer_reveal' && isAnswered(item, session.responses[item.number] ?? emptyResponse(item))).length;
    return (
      <>
        <div className="runner-controls exam-bar">
          <span>Question {session.index + 1} of {session.questions.length} · {answered} answered</span>
          <span className={`exam-clock ${remaining <= LOW_TIME_SECONDS ? 'is-low' : ''}`} role="timer" aria-label="Time left">{formatClock(remaining)}</span>
          <button type="button" className="button button-text" onClick={abandon}>Abandon</button>
          <button type="button" className="button button-primary" onClick={requestFinish}>Finish exam</button>
        </div>
        <ExamQuestion key={question.number} question={question} response={session.responses[question.number] ?? emptyResponse(question)} onChange={next => answer(question, next)} index={session.index} total={session.questions.length} />
        <div className="exam-actions exam-steps">
          <button type="button" className="button button-text" disabled={session.index === 0} onClick={() => update({ index: session.index - 1 })}>Previous</button>
          <button type="button" className="button button-primary" disabled={session.index === session.questions.length - 1} onClick={() => update({ index: session.index + 1 })}>Next</button>
        </div>
        <QuestionNav questions={session.questions} responses={session.responses} current={session.index} onGo={index => update({ index })} />
      </>
    );
  }
  if (phase === 'selfcheck') {
    return <SelfCheck questions={session.questions} grades={session.selfGrades} onGrade={(number, value) => update({ selfGrades: { ...session.selfGrades, [number]: value } })} onDone={() => update({ phase: 'result' })} />;
  }
  if (phase === 'result') return <ExamResult session={session} backUrl={examUrl} onRetry={() => setSession(null)} />;

  return (
    <>
      {breadcrumbs}
      <Status isLoading={exam.isLoading && !exam.data} error={exam.error} />
      {exam.data && (
        <>
          <h1 className="page-title">Exam mode · {exam.data.code}</h1>
          {exam.data.status_counts.Verified === 0
            ? <p className="message">This exam has no verified questions yet.</p>
            : <ExamSetup exam={exam.data} onStarted={start} />}
        </>
      )}
    </>
  );
}
