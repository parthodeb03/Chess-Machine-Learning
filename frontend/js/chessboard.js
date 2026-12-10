import { PIECE_GLYPHS, escapeHtml } from './api.js';
import { loadPrefs, subscribePrefs } from './prefs.js';

const FILES = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];
const RANKS = ['8', '7', '6', '5', '4', '3', '2', '1'];

export function parseFen(fen) {
  const [placement] = fen.split(' ');
  const board = {};
  let rank = 7;
  let file = 0;
  for (const token of placement) {
    if (token === '/') {
      rank -= 1;
      file = 0;
      continue;
    }
    if (/\d/.test(token)) {
      file += Number(token);
      continue;
    }
    board[`${FILES[file]}${rank + 1}`] = {
      color: token === token.toUpperCase() ? 'w' : 'b',
      type: token.toUpperCase(),
    };
    file += 1;
  }
  return board;
}

export function squareColor(square) {
  const file = FILES.indexOf(square[0]);
  const rank = Number(square[1]) - 1;
  return (file + rank) % 2 === 0 ? 'dark' : 'light';
}

export class ChessBoard {
  constructor(container, options = {}) {
    this.container = typeof container === 'string' ? document.querySelector(container) : container;
    this.fen = options.fen || 'start';
    this.orientation = options.orientation || 'white';
    this.legalMoves = options.legalMoves || [];
    this.interactive = options.interactive !== false;
    this.onMove = options.onMove || (() => {});
    this.lastMove = options.lastMove || null;
    this.selected = null;
    this.checkSquare = null;
    this.disabled = false;
    this.preferences = loadPrefs();
    this._build();
    this.render();
    // Observer pattern: preference changes propagate to every live board.
    this._unsubscribePrefs = subscribePrefs((prefs) => {
      this.preferences = prefs;
      this.render();
    });
  }

  _build() {
    this.container.classList.add('chessboard-wrap');
    this.container.innerHTML = `
      <div class="board-coordinates board-coordinates-top" aria-hidden="true"></div>
      <div class="board-coordinates board-coordinates-left" aria-hidden="true"></div>
      <div class="chessboard" role="grid" aria-label="Chess board"></div>
      <div class="promotion-overlay" hidden>
        <div class="promotion-card">
          <p>Choose promotion</p>
          <div class="promotion-options"></div>
        </div>
      </div>
    `;
    this.boardEl = this.container.querySelector('.chessboard');
    this.promoOverlay = this.container.querySelector('.promotion-overlay');
    this.boardEl.addEventListener('click', (event) => this._handleClick(event));
    this.promoOverlay.addEventListener('click', (event) => {
      const option = event.target.closest('[data-promotion]');
      if (option) {
        const promotion = option.dataset.promotion;
        this.promoOverlay.hidden = true;
        this.onMove(this._pendingFrom, this._pendingTo, promotion);
      }
      if (event.target === this.promoOverlay) this.promoOverlay.hidden = true;
    });
  }

  setPosition({ fen, legalMoves = [], lastMove = null, inCheck = false, turn = 'white', disabled = false }) {
    this.fen = fen;
    this.legalMoves = legalMoves;
    this.lastMove = lastMove;
    this.disabled = disabled;
    this.selected = null;
    this.checkSquare = null;
    if (inCheck) {
      const board = parseFen(fen);
      const king = Object.entries(board).find(([, piece]) => piece.type === 'K' && piece.color === (turn === 'white' ? 'w' : 'b'));
      this.checkSquare = king ? king[0] : null;
    }
    this.render();
  }

  setOrientation(orientation) {
    this.orientation = orientation;
    this.container.classList.toggle('flipped', orientation === 'black');
    this.render();
  }

  render() {
    const pieces = parseFen(this.fen);
    const ranks = this.orientation === 'white' ? RANKS : [...RANKS].reverse();
    const files = this.orientation === 'white' ? FILES : [...FILES].reverse();
    const prefs = loadPrefs();
    this.container.classList.toggle('hide-coordinates', !prefs.coordinates);
    this.boardEl.innerHTML = '';
    for (const rank of ranks) {
      for (const file of files) {
        const square = `${file}${rank}`;
        const piece = pieces[square];
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `square ${squareColor(square)}`;
        button.dataset.square = square;
        button.setAttribute('role', 'gridcell');
        button.setAttribute('aria-label', `${square}${piece ? ` ${piece.color === 'w' ? 'white' : 'black'} ${piece.type}` : ' empty'}`);
        if (this.lastMove && (square === this.lastMove.from || square === this.lastMove.to)) button.classList.add('last-move');
        if (this.selected === square) button.classList.add('selected');
        if (this.checkSquare === square) button.classList.add('in-check');
        if (this.selected && this._isLegalTarget(square)) {
          button.classList.add(piece ? 'capture-target' : 'move-target');
          button.innerHTML = `<span class="move-dot"></span>`;
        }
        if (piece) {
          const glyph = document.createElement('span');
          glyph.className = `piece piece-${piece.color}`;
          glyph.textContent = PIECE_GLYPHS[piece.type];
          button.appendChild(glyph);
        }
        this.boardEl.appendChild(button);
      }
    }
    this._renderCoordinates(files, ranks);
  }

  _renderCoordinates(files, ranks) {
    const top = this.container.querySelector('.board-coordinates-top');
    const left = this.container.querySelector('.board-coordinates-left');
    top.innerHTML = files.map((file) => `<span>${file}</span>`).join('');
    left.innerHTML = ranks.map((rank) => `<span>${rank}</span>`).join('');
  }

  _legalTargets(from) {
    return this.legalMoves.filter((move) => move.from === from);
  }

  _isLegalTarget(square) {
    return this._legalTargets(this.selected).some((move) => move.to === square);
  }

  _handleClick(event) {
    if (this.disabled || !this.interactive) return;
    const squareEl = event.target.closest('.square');
    if (!squareEl) return;
    const square = squareEl.dataset.square;
    if (this.selected && this._isLegalTarget(square)) {
      const candidates = this._legalTargets(this.selected).filter((move) => move.to === square);
      if (candidates.some((move) => move.promotion)) {
        this._pendingFrom = this.selected;
        this._pendingTo = square;
        this._showPromotion(candidates);
        return;
      }
      this.onMove(this.selected, square, null);
      this.selected = null;
      this.render();
      return;
    }
    const piece = parseFen(this.fen)[square];
    if (piece) {
      const hasMoves = this.legalMoves.some((move) => move.from === square);
      if (hasMoves) {
        this.selected = square;
        this.render();
      } else {
        this.selected = null;
        this.render();
      }
    } else {
      this.selected = null;
      this.render();
    }
  }

  _showPromotion(candidates) {
    const options = this.promoOverlay.querySelector('.promotion-options');
    const promotions = [...new Set(candidates.map((move) => move.promotion).filter(Boolean))];
    options.innerHTML = promotions.map((promotion) => (
      `<button class="promotion-option" data-promotion="${promotion}">
        <span>${PIECE_GLYPHS[promotion.toUpperCase()]}</span>
        <small>${escapeHtml(promotion.toUpperCase())}</small>
      </button>`
    )).join('');
    this.promoOverlay.hidden = false;
  }
}
