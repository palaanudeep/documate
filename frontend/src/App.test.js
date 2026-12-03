import { render, screen, cleanup } from '@testing-library/react';
import { Cookies, CookiesProvider } from 'react-cookie';
import axios from 'axios';
import App from './App';

jest.mock('axios', () => ({
  __esModule: true,
  default: {
    post: jest.fn(() => Promise.resolve({ data: {} })),
    get: jest.fn(() => Promise.resolve({ data: {} })),
  },
}));

function renderApp(user) {
  const cookies = new Cookies();
  cookies.remove('user', { path: '/' });
  if (user) {
    cookies.set('user', user, { path: '/' });
  }
  return render(
    <CookiesProvider cookies={cookies}>
      <App />
    </CookiesProvider>
  );
}

beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = jest.fn();
});

afterEach(() => {
  cleanup();
  document.cookie.split(';').forEach((cookie) => {
    const name = cookie.split('=')[0].trim();
    if (name) {
      document.cookie = `${name}=;expires=${new Date(0).toUTCString()};path=/`;
    }
  });
  jest.clearAllMocks();
});

test('shows the login form for signed-out visitors', () => {
  renderApp();
  expect(screen.getByRole('heading', { name: /login/i })).toBeInTheDocument();
  expect(screen.getByPlaceholderText(/enter email/i)).toBeInTheDocument();
  expect(screen.getByPlaceholderText(/^password$/i)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: /register/i })).toBeInTheDocument();
  expect(screen.getByText('DocuMate')).toBeInTheDocument();
  expect(axios.post).not.toHaveBeenCalled();
});

test('shows the document Q&A workspace when signed in', () => {
  renderApp({ email: 'reader@example.com', token: 'test-token' });
  expect(
    screen.getByText(/Submit a PDF Document or Website URL to start Q&A/i)
  ).toBeInTheDocument();
  expect(screen.getByPlaceholderText(/paste a website URL/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /load url/i })).toBeInTheDocument();
  expect(
    screen.getByPlaceholderText(/upload a document or URL to start Q&A/i)
  ).toBeInTheDocument();
  expect(screen.getByRole('link', { name: /logout/i })).toBeInTheDocument();
  expect(axios.post).not.toHaveBeenCalled();
});
