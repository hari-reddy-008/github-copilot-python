// Client-side rendering and interaction for the Flask-backed Sudoku.
const SIZE = 9;
const DIFFICULTY_CLUES = {
  easy: 45,
  medium: 35,
  hard: 27
};
const LEADERBOARD_KEY = 'sudokuLeaderboard';
const THEME_KEY = 'sudokuTheme';
const VALID_DIFFICULTIES = new Set(Object.keys(DIFFICULTY_CLUES));

let puzzle = [];
let activeDifficulty = 'medium';
let activeGameId = null;
let hintsUsed = 0;
let gameLoaded = false;
let completionHandled = false;
let hintRequestPending = false;
let gameGeneration = 0;
let newGameRequestId = 0;
let checkRequestId = 0;
let timerInterval = null;
let timerStartedAt = null;
let elapsedSeconds = 0;

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error('The server returned an invalid response.');
  }
  if (!response.ok) {
    const error = new Error(
      data.error || `Request failed with status ${response.status}.`
    );
    error.status = response.status;
    throw error;
  }
  const gameId = response.headers.get('X-Game-ID');
  if (gameId) data.gameId = gameId;
  return data;
}

function setMessage(text, kind = 'info') {
  const message = document.getElementById('message');
  message.dataset.state = kind;
  message.textContent = text;
}

function showError(error, prefix) {
  const detail = error instanceof Error ? error.message : 'An unexpected error occurred.';
  setMessage(`${prefix}: ${detail}`, 'error');
}

function formatTime(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

function renderTimer() {
  document.getElementById('timer').textContent = formatTime(elapsedSeconds);
}

function updateTimer() {
  if (timerStartedAt === null) return;
  elapsedSeconds = Math.floor((Date.now() - timerStartedAt) / 1000);
  renderTimer();
}

function resetTimer() {
  if (timerInterval !== null) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
  timerStartedAt = null;
  elapsedSeconds = 0;
  renderTimer();
}

function startTimer() {
  resetTimer();
  timerStartedAt = Date.now();
  updateTimer();
  timerInterval = setInterval(updateTimer, 1000);
}

function stopTimer() {
  if (timerInterval !== null) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
  updateTimer();
  timerStartedAt = null;
}

function setHintsUsed(count) {
  hintsUsed = count;
  document.getElementById('hints-used').textContent = String(hintsUsed);
}

function createBoardElement() {
  const boardDiv = document.getElementById('sudoku-board');
  boardDiv.innerHTML = '';
  for (let row = 0; row < SIZE; row++) {
    const rowDiv = document.createElement('div');
    rowDiv.className = 'sudoku-row';
    rowDiv.setAttribute('role', 'group');
    rowDiv.setAttribute('aria-label', `Row ${row + 1}`);
    for (let col = 0; col < SIZE; col++) {
      const input = document.createElement('input');
      input.type = 'text';
      input.inputMode = 'numeric';
      input.autocomplete = 'off';
      input.maxLength = 1;
      input.pattern = '[1-9]';
      input.className = 'sudoku-cell';
      input.dataset.row = String(row);
      input.dataset.col = String(col);
      input.setAttribute('aria-label', `Row ${row + 1}, column ${col + 1}, empty`);
      if ((Math.floor(row / 3) + Math.floor(col / 3)) % 2 === 1) {
        input.classList.add('box-shaded');
      }
      rowDiv.appendChild(input);
    }
    boardDiv.appendChild(rowDiv);
  }
}

function getInputs() {
  return Array.from(document.querySelectorAll('#sudoku-board .sudoku-cell'));
}

function readBoardValues() {
  const inputs = getInputs();
  const board = [];
  for (let row = 0; row < SIZE; row++) {
    board[row] = [];
    for (let col = 0; col < SIZE; col++) {
      const value = inputs[row * SIZE + col].value;
      board[row][col] = value ? Number.parseInt(value, 10) : 0;
    }
  }
  return board;
}

function updateNumberCounts() {
  const counts = Array(SIZE + 1).fill(0);
  for (const row of readBoardValues()) {
    for (const value of row) {
      if (value >= 1 && value <= SIZE) counts[value] += 1;
    }
  }

  for (let digit = 1; digit <= SIZE; digit++) {
    const item = document.querySelector(`[data-number-item="${digit}"]`);
    const count = document.querySelector(`[data-number-count="${digit}"]`);
    count.textContent = `${counts[digit]}/${SIZE}`;
    item.classList.toggle('reached', counts[digit] === SIZE);
    item.classList.toggle('over-limit', counts[digit] > SIZE);
    count.setAttribute(
      'aria-label',
      `Digit ${digit} appears ${counts[digit]} times; target ${SIZE}`
    );
  }
}

function markDuplicateCells(indices, values, inputs, conflicts) {
  const cellsByValue = new Map();
  for (const index of indices) {
    const value = values[Math.floor(index / SIZE)][index % SIZE];
    if (value === 0) continue;
    if (!cellsByValue.has(value)) cellsByValue.set(value, []);
    cellsByValue.get(value).push(index);
  }

  for (const matchingCells of cellsByValue.values()) {
    if (matchingCells.length < 2) continue;
    for (const index of matchingCells) {
      if (!inputs[index].disabled) conflicts.add(index);
    }
  }
}

function findConflicts() {
  const values = readBoardValues();
  const inputs = getInputs();
  const conflicts = new Set();

  for (let index = 0; index < SIZE; index++) {
    const row = Array.from({length: SIZE}, (_, col) => index * SIZE + col);
    const column = Array.from({length: SIZE}, (_, rowIndex) => rowIndex * SIZE + index);
    markDuplicateCells(row, values, inputs, conflicts);
    markDuplicateCells(column, values, inputs, conflicts);
  }

  for (let boxRow = 0; boxRow < SIZE; boxRow += 3) {
    for (let boxCol = 0; boxCol < SIZE; boxCol += 3) {
      const box = [];
      for (let row = boxRow; row < boxRow + 3; row++) {
        for (let col = boxCol; col < boxCol + 3; col++) {
          box.push(row * SIZE + col);
        }
      }
      markDuplicateCells(box, values, inputs, conflicts);
    }
  }
  return conflicts;
}

function refreshConflicts(announce = false) {
  const inputs = getInputs();
  for (const input of inputs) {
    input.classList.remove('conflict', 'incorrect');
    if (!input.disabled) input.setAttribute('aria-invalid', 'false');
  }

  const conflicts = findConflicts();
  for (const index of conflicts) {
    inputs[index].classList.add('conflict');
    inputs[index].setAttribute('aria-invalid', 'true');
  }

  if (announce) {
    if (conflicts.size > 0) {
      setMessage(
        `Conflicts found in ${conflicts.size} editable cell${conflicts.size === 1 ? '' : 's'}.`,
        'error'
      );
    } else {
      setMessage('No duplicate numbers in any row, column, or box.', 'info');
    }
  }
  return conflicts;
}

function renderPuzzle(newPuzzle) {
  puzzle = newPuzzle.map(row => row.slice());
  createBoardElement();
  const inputs = getInputs();
  for (let row = 0; row < SIZE; row++) {
    for (let col = 0; col < SIZE; col++) {
      const index = row * SIZE + col;
      const value = puzzle[row][col];
      const input = inputs[index];
      if (value !== 0) {
        input.value = String(value);
        input.disabled = true;
        input.classList.add('prefilled');
        input.setAttribute(
          'aria-label',
          `Row ${row + 1}, column ${col + 1}, given ${value}, locked`
        );
      }
    }
  }
  updateNumberCounts();
  refreshConflicts();
}

function isValidPuzzle(board) {
  return Array.isArray(board)
    && board.length === SIZE
    && board.every(row => (
      Array.isArray(row)
      && row.length === SIZE
      && row.every(value => Number.isInteger(value) && value >= 0 && value <= SIZE)
    ));
}

async function newGame() {
  const requestId = ++newGameRequestId;
  gameGeneration += 1;
  checkRequestId += 1;
  hintRequestPending = false;
  document.getElementById('hint-button').disabled = false;
  document.getElementById('check-solution').disabled = false;
  gameLoaded = false;
  completionHandled = false;
  resetTimer();
  setHintsUsed(0);

  const selector = document.getElementById('difficulty-selector');
  activeGameId = null;
  const selectedDifficulty = selector.value;
  const clues = DIFFICULTY_CLUES[selectedDifficulty];
  const label = selector.options[selector.selectedIndex].text;
  document.getElementById('current-difficulty').textContent =
    `Current difficulty: ${label}`;
  document.getElementById('sudoku-board').setAttribute('aria-busy', 'true');
  setMessage(`Loading ${label.toLowerCase()} puzzle...`, 'info');

  try {
    const data = await fetchJson(`/new?clues=${clues}`);
    if (requestId !== newGameRequestId) return;
    if (!data || !isValidPuzzle(data.puzzle)) {
      throw new Error('The server returned an invalid puzzle.');
    }
    if (typeof data.gameId !== 'string' || data.gameId.length < 32) {
      throw new Error('The server did not provide a valid game session.');
    }
    renderPuzzle(data.puzzle);
    activeGameId = data.gameId;
    activeDifficulty = selectedDifficulty;
    gameLoaded = true;
    startTimer();
    setMessage(`${label} puzzle loaded.`, 'info');
  } catch (error) {
    if (requestId !== newGameRequestId) return;
    showError(error, 'Unable to start a new game');
  } finally {
    if (requestId === newGameRequestId) {
      document.getElementById('sudoku-board').setAttribute('aria-busy', 'false');
    }
  }
}

function handleBoardInput(event) {
  const input = event.target;
  if (!input.matches('.sudoku-cell') || input.disabled) return;

  checkRequestId += 1;
  const value = input.value.replace(/[^1-9]/g, '').slice(0, 1);
  input.value = value;
  input.classList.remove('incorrect');
  const conflicts = refreshConflicts(true);
  updateNumberCounts();

  const boardIsFull = readBoardValues().every(row => row.every(cell => cell !== 0));
  if (gameLoaded && boardIsFull && conflicts.size === 0) {
    checkSolution();
  }
}

function handleBoardKeydown(event) {
  const directions = {
    ArrowUp: [-1, 0],
    ArrowDown: [1, 0],
    ArrowLeft: [0, -1],
    ArrowRight: [0, 1]
  };
  const direction = directions[event.key];
  if (!direction || !event.target.matches('.sudoku-cell')) return;

  let row = Number(event.target.dataset.row) + direction[0];
  let col = Number(event.target.dataset.col) + direction[1];
  while (row >= 0 && row < SIZE && col >= 0 && col < SIZE) {
    const next = document.querySelector(
      `.sudoku-cell[data-row="${row}"][data-col="${col}"]`
    );
    if (next && !next.disabled) {
      event.preventDefault();
      next.focus();
      return;
    }
    row += direction[0];
    col += direction[1];
  }
}

function setLeaderboardStatus(message) {
  document.getElementById('leaderboard-status').textContent = message;
}

function isValidScore(entry) {
  return entry !== null
    && typeof entry === 'object'
    && typeof entry.playerName === 'string'
    && entry.playerName.trim().length > 0
    && entry.playerName.trim().length <= 30
    && Number.isInteger(entry.elapsedSeconds)
    && entry.elapsedSeconds >= 0
    && VALID_DIFFICULTIES.has(entry.difficulty)
    && Number.isInteger(entry.hintsUsed)
    && entry.hintsUsed >= 0;
}

function sortScores(scores) {
  return scores.sort((left, right) => (
    left.elapsedSeconds - right.elapsedSeconds
    || left.playerName.localeCompare(right.playerName)
  )).slice(0, 10);
}

function readLeaderboard() {
  try {
    const stored = window.localStorage.getItem(LEADERBOARD_KEY);
    if (stored === null) return [];
    const parsed = JSON.parse(stored);
    if (!Array.isArray(parsed)) throw new Error('Leaderboard must be an array.');
    const validScores = parsed.filter(isValidScore);
    if (validScores.length !== parsed.length) {
      setLeaderboardStatus('Some invalid saved scores were ignored.');
    }
    return sortScores(validScores);
  } catch (error) {
    setLeaderboardStatus('Saved scores could not be read and were ignored.');
    return [];
  }
}

function renderLeaderboard(scores) {
  const body = document.getElementById('leaderboard-entries');
  body.innerHTML = '';
  if (scores.length === 0) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 4;
    cell.textContent = 'No completed games yet.';
    row.appendChild(cell);
    body.appendChild(row);
    return;
  }

  for (const score of scores) {
    const row = document.createElement('tr');
    const values = [
      score.playerName,
      formatTime(score.elapsedSeconds),
      score.difficulty[0].toUpperCase() + score.difficulty.slice(1),
      String(score.hintsUsed)
    ];
    for (const value of values) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.appendChild(cell);
    }
    body.appendChild(row);
  }
}

function saveScore() {
  const enteredName = window.prompt(
    `Solved in ${formatTime(elapsedSeconds)} with ${hintsUsed} hints. Enter your name for the leaderboard (1–30 characters):`
  );
  if (enteredName === null) {
    setMessage(
      `Puzzle solved in ${formatTime(elapsedSeconds)}. Leaderboard entry skipped.`,
      'success'
    );
    return;
  }

  const playerName = enteredName.trim();
  if (playerName.length === 0 || playerName.length > 30) {
    setMessage('Puzzle solved, but names must contain 1–30 characters.', 'error');
    return;
  }

  const scores = readLeaderboard();
  scores.push({
    playerName,
    elapsedSeconds,
    difficulty: activeDifficulty,
    hintsUsed
  });
  const topScores = sortScores(scores);
  renderLeaderboard(topScores);
  try {
    window.localStorage.setItem(LEADERBOARD_KEY, JSON.stringify(topScores));
    setLeaderboardStatus('Score saved on this device.');
  } catch (error) {
    setLeaderboardStatus('The score could not be saved in this browser.');
  }
}

function handleSolvedPuzzle() {
  if (completionHandled) return;
  completionHandled = true;
  stopTimer();
  for (const input of getInputs()) input.disabled = true;
  setMessage(
    `Congratulations! You solved it in ${formatTime(elapsedSeconds)} with ${hintsUsed} hints.`,
    'success'
  );
  saveScore();
}

async function checkSolution() {
  if (!gameLoaded) {
    setMessage('Start a new game before checking a solution.', 'error');
    return;
  }
  if (hintRequestPending) return;

  const requestId = ++checkRequestId;
  const thisGame = gameGeneration;
  const board = readBoardValues();
  let data;
  try {
    data = await fetchJson('/check', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Game-ID': activeGameId
      },
      body: JSON.stringify({board})
    });
  } catch (error) {
    if (thisGame !== gameGeneration || requestId !== checkRequestId) return;
    showError(error, 'Unable to check the solution');
    return;
  }
  if (thisGame !== gameGeneration || requestId !== checkRequestId) return;
  if (!Array.isArray(data.incorrect) || typeof data.solved !== 'boolean') {
    showError(new Error('The server returned an invalid check result.'), 'Unable to check the solution');
    return;
  }

  const incorrect = new Set(data.incorrect.map(cell => cell[0] * SIZE + cell[1]));
  const inputs = getInputs();
  for (let index = 0; index < inputs.length; index++) {
    const input = inputs[index];
    if (input.disabled) continue;
    input.classList.remove('conflict', 'incorrect');
    input.setAttribute('aria-invalid', 'false');
    if (incorrect.has(index)) {
      input.classList.add('incorrect');
      input.setAttribute('aria-invalid', 'true');
    }
  }

  if (data.solved) {
    handleSolvedPuzzle();
  } else if (incorrect.size > 0) {
    setMessage('Some entered values are incorrect. Review the highlighted cells.', 'error');
  } else {
    setMessage('Puzzle incomplete. Fill every cell before it can be marked solved.', 'info');
  }
}

async function requestHint() {
  if (!gameLoaded) {
    setMessage('Start a new game before requesting a hint.', 'error');
    return;
  }
  if (hintRequestPending) return;

  const thisGame = gameGeneration;
  const board = readBoardValues();
  hintRequestPending = true;
  document.getElementById('hint-button').disabled = true;
  document.getElementById('check-solution').disabled = true;
  for (const input of getInputs()) {
    if (!input.disabled) input.disabled = true;
  }

  let data;
  try {
    data = await fetchJson('/hint', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Game-ID': activeGameId
      },
      body: JSON.stringify({board})
    });
  } catch (error) {
    if (thisGame !== gameGeneration) return;
    if (error instanceof Error && error.status === 409) {
      setMessage(error.message, 'info');
    } else {
      showError(error, 'Unable to get a hint');
    }
    data = null;
  } finally {
    if (thisGame === gameGeneration) {
      hintRequestPending = false;
      document.getElementById('hint-button').disabled = false;
      document.getElementById('check-solution').disabled = false;
      for (const input of getInputs()) {
        if (!input.classList.contains('prefilled') && !input.classList.contains('hinted')) {
          input.disabled = false;
        }
      }
    }
  }
  if (data === null) return;
  if (thisGame !== gameGeneration) return;

  const {row, col, value, hints_used: serverHintsUsed} = data;
  if (
    !Number.isInteger(row) || row < 0 || row >= SIZE
    || !Number.isInteger(col) || col < 0 || col >= SIZE
    || !Number.isInteger(value) || value < 1 || value > SIZE
    || !Number.isInteger(serverHintsUsed) || serverHintsUsed < 1
  ) {
    showError(new Error('The server returned an invalid hint.'), 'Unable to get a hint');
    return;
  }

  const input = getInputs()[row * SIZE + col];
  if (!input || input.classList.contains('prefilled') || input.value !== '') {
    showError(new Error('The selected hint cell is not empty.'), 'Unable to get a hint');
    return;
  }
  input.value = String(value);
  input.disabled = true;
  input.classList.add('hinted');
  input.setAttribute(
    'aria-label',
    `Row ${row + 1}, column ${col + 1}, hinted value ${value}, locked`
  );
  setHintsUsed(serverHintsUsed);
  updateNumberCounts();
  refreshConflicts();
  setMessage(`Hint: row ${row + 1}, column ${col + 1} is ${value}.`, 'info');

  const boardIsFull = readBoardValues().every(currentRow => (
    currentRow.every(cell => cell !== 0)
  ));
  if (boardIsFull) await checkSolution();
}

function initializeTheme() {
  let theme = 'light';
  try {
    const savedTheme = window.localStorage.getItem(THEME_KEY);
    if (savedTheme === 'dark' || savedTheme === 'light') theme = savedTheme;
  } catch (error) {
    setLeaderboardStatus('Theme preference could not be read.');
  }

  applyTheme(theme, false);
  document.getElementById('theme-toggle').addEventListener('click', () => {
    const nextTheme = document.documentElement.dataset.theme === 'dark'
      ? 'light'
      : 'dark';
    applyTheme(nextTheme, true);
  });
}

function applyTheme(theme, persist) {
  document.documentElement.dataset.theme = theme;
  const toggle = document.getElementById('theme-toggle');
  toggle.setAttribute('aria-pressed', String(theme === 'dark'));
  toggle.textContent = theme === 'dark' ? 'Use light mode' : 'Use dark mode';
  if (!persist) return;

  try {
    window.localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    setLeaderboardStatus('Theme preference could not be saved.');
  }
}

window.addEventListener('load', () => {
  document.getElementById('sudoku-board').addEventListener('input', handleBoardInput);
  document.getElementById('sudoku-board').addEventListener('keydown', handleBoardKeydown);
  document.getElementById('new-game').addEventListener('click', newGame);
  document.getElementById('check-solution').addEventListener('click', checkSolution);
  document.getElementById('hint-button').addEventListener('click', requestHint);
  document.getElementById('difficulty-selector').addEventListener('change', newGame);

  initializeTheme();
  renderLeaderboard(readLeaderboard());
  renderTimer();
  setHintsUsed(0);
  newGame();
});
