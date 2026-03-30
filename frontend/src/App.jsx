import ChatPanel from './components/ChatPanel';
import FileExplorerPanel from './components/FileExplorerPanel';

const styles = `
  .app-container {
    display: flex;
    height: 100vh;
    overflow: hidden;
  }
  .panel {
    flex: 1;
    overflow: auto;
  }
  @media (max-width: 768px) {
    .app-container {
      flex-direction: column;
      height: auto;
    }
    .panel {
      height: 100vh;
    }
  }
`;

export default function App() {
  return (
    <>
      <style>{styles}</style>
      <div className="app-container">
        <div className="panel">
          <ChatPanel />
        </div>
        <div className="panel">
          <FileExplorerPanel />
        </div>
      </div>
    </>
  );
}
