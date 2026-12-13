import { ApiError, createGuest, login, register } from './api.js';

export const PASSWORD_MIN = 8;
export const USERNAME_MIN = 3;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const USERNAME_PATTERN = /^[\w\- ]+$/;

export function validateCredentials({ email, password, username }, needsUsername = false) {
  const cleanEmail = (email || '').trim();
  const cleanUsername = (username || '').trim();
  if (!cleanEmail) return 'Enter your email address.';
  if (!EMAIL_PATTERN.test(cleanEmail)) return 'Enter a valid email address, for example you@example.com.';
  if (needsUsername) {
    if (!cleanUsername) return 'Enter a username.';
    if (cleanUsername.length < USERNAME_MIN) return `The username must have at least ${USERNAME_MIN} characters.`;
    if (cleanUsername.length > 40) return 'The username must have 40 characters or fewer.';
    if (!USERNAME_PATTERN.test(cleanUsername)) return 'The username can use letters, numbers, spaces, _ and -.';
  }
  if (!password) return 'Enter your password.';
  if (password.length < PASSWORD_MIN) return `The password must have at least ${PASSWORD_MIN} characters.`;
  return '';
}

export function authErrorMessage(error) {
  if (!error) return 'Something went wrong. Try again.';
  if (error.status === 401) return 'Wrong email or password.';
  if (error.status === 409) return 'That email or username is already used.';
  if (error.status === 422) return 'Some values are not valid. Check the email, username, and password.';
  if (error.status === 429) return 'Too many attempts. Wait a moment, then try again.';
  if (error instanceof TypeError) return 'Cannot reach the server. Start the backend on port 8000.';
  return error.message || 'Something went wrong. Try again.';
}

export async function signIn({ email, password }) {
  const problem = validateCredentials({ email, password });
  if (problem) throw new Error(problem);
  try {
    return await login(email.trim(), password);
  } catch (error) {
    throw new Error(authErrorMessage(error));
  }
}

export async function signUp({ email, username, password }) {
  const problem = validateCredentials({ email, username, password }, true);
  if (problem) throw new Error(problem);
  try {
    return await register(email.trim(), username.trim(), password);
  } catch (error) {
    throw new Error(authErrorMessage(error));
  }
}

export async function continueAsGuest() {
  try {
    return await createGuest();
  } catch (error) {
    throw new Error(authErrorMessage(error));
  }
}

export { ApiError };
