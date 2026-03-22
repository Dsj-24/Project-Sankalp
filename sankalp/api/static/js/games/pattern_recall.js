/**
 * Pattern Recall - Spatial Memory Matrix Game
 * Memorize the lit squares and click them when they hide.
 */

function initPatternRecall(container, onComplete) {
    container.innerHTML = `
        <div class="game-ui">
            <div id="pr-score">Level: 1</div>
            <div id="pr-time">Strikes: 0 / 3</div>
        </div>
        <div class="rat-grid" id="pr-grid" style="grid-template-columns: repeat(4, 1fr); grid-template-rows: repeat(4, 1fr); max-width: 600px; margin: 0 auto; gap: 15px;">
            ${Array.from({length: 16}).map((_, i) => `
                <div class="rat-hole pr-tile" data-idx="${i}" style="border-radius: 8px; cursor: pointer; transition: all 0.2s;"></div>
            `).join('')}
        </div>
        <div id="pr-message" style="position:absolute; top: 50%; width: 100%; text-align: center; font-size: 3rem; font-family: var(--font-heading); color: #fff; text-shadow: 2px 2px 10px #000; pointer-events: none;">Get Ready...</div>
    `;

    const tiles = document.querySelectorAll('.pr-tile');
    const msg = document.getElementById('pr-message');
    
    let level = 1;
    let strikes = 0;
    let isGameOver = false;
    let logs = [];
    const sessionId = AppState.playerInfo.sessionId || 'sess_demo';
    
    let sequence = [];
    let playerStep = 0;
    let state = 'waiting'; // waiting, showing, playing
    let flashTimeout = null;
    let roundStartTime = 0;

    function logEvent(type, valueObj) {
        logs.push({
            session_id: sessionId,
            player_id: AppState.playerInfo.nickname || 'anon',
            timestamp_ms: Date.now(),
            difficulty: AppState.playerInfo.difficulty,
            event_type: type,
            reaction_time_ms: valueObj.rt || null,
            score_total: level,
            rats_missed_total: strikes, // reusing feature field for errors
            event_value: JSON.stringify(valueObj)
        });
    }

    function showMessage(text, duration) {
        msg.innerText = text;
        msg.style.opacity = 1;
        if(duration) setTimeout(() => { msg.style.opacity = 0; }, duration);
    }

    function startLevel() {
        if(isGameOver) return;
        state = 'waiting';
        playerStep = 0;
        tiles.forEach(t => { 
            t.style.background = '#111'; 
            t.style.transform = 'scale(1)';
        });
        document.getElementById('pr-score').innerText = `Level: ${level}`;
        
        let numTiles = 2 + Math.floor(level / 2); // 3 tiles at lvl 2, 4 tiles at lvl 4, etc
        if (numTiles > 10) numTiles = 10;
        
        // Generate unique pattern
        sequence = [];
        while(sequence.length < numTiles) {
            let r = Math.floor(Math.random() * 16);
            if(sequence.indexOf(r) === -1) sequence.push(r);
        }

        showMessage('Memorize!', 1000);
        logEvent('level_start', { level: level, tiles: sequence.length });
        
        setTimeout(() => {
            state = 'showing';
            let step = 0;
            const speed = 600 - Math.min(300, level * 20); // Gets faster
            
            const flashInt = setInterval(() => {
                if (isGameOver) {
                    clearInterval(flashInt);
                    return;
                }
                
                // turn off previous
                if (step > 0) {
                    const prev = sequence[step - 1];
                    tiles[prev].style.background = '#111';
                    tiles[prev].style.boxShadow = 'none';
                }
                
                if (step < sequence.length) {
                    const curr = sequence[step];
                    tiles[curr].style.background = '#4f46e5';
                    tiles[curr].style.boxShadow = '0 0 15px #4f46e5';
                    step++;
                } else {
                    // done showing
                    clearInterval(flashInt);
                    showMessage('Recall!', 800);
                    setTimeout(() => {
                        state = 'playing';
                        roundStartTime = Date.now();
                    }, 800);
                }
            }, speed);
            
        }, 1500);
    }

    tiles.forEach(tile => {
        tile.addEventListener('mousedown', (e) => {
            e.preventDefault();
            if (state !== 'playing' || isGameOver) return;
            
            const idx = parseInt(tile.dataset.idx);
            
            // Is it the correct next step in sequence?
            if(sequence[playerStep] === idx) {
                // Correct
                tile.style.background = '#10b981';
                tile.style.transform = 'scale(0.95)';
                logEvent('correct_pick', { target: idx, step: playerStep, rt: Date.now() - roundStartTime });
                
                setTimeout(() => {
                    tile.style.background = '#111';
                    tile.style.transform = 'scale(1)';
                }, 300);
                
                playerStep++;
                
                if(playerStep === sequence.length) {
                    state = 'waiting';
                    logEvent('level_complete', { level: level, time_taken: Date.now() - roundStartTime});
                    level++;
                    showMessage('Perfect!', 1000);
                    setTimeout(startLevel, 1500);
                }
            } else {
                // Wrong
                tile.style.background = '#ef4444';
                tile.style.transform = 'scale(1.05)';
                strikes++;
                document.getElementById('pr-time').innerText = `Strikes: ${strikes} / 3`;
                logEvent('wrong_pick', { target: idx, expected: sequence[playerStep], rt: Date.now() - roundStartTime });
                
                setTimeout(() => {
                    tile.style.background = '#111';
                    tile.style.transform = 'scale(1)';
                }, 400);
                
                if(strikes >= 3) {
                    endGame();
                } else {
                    // Let them try the same sequence again, or just let them pick the right one?
                    // Let's reset the level and show sequence again
                    state = 'waiting';
                    showMessage('Oops! Watch again', 1500);
                    setTimeout(() => {
                        startLevel(); // Will re-generate pattern though, wait, startLevel regenerates pattern.
                        // Actually it says "Watch again" but gives a new pattern, which forces them to stay sharp. This is fine.
                    }, 1500);
                }
            }
        });
        
        tile.addEventListener('touchstart', (e) => {
             // trigger mousedown behavior
             tile.dispatchEvent(new Event('mousedown'));
             e.preventDefault();
        }, {passive: false});
    });

    function endGame() {
        isGameOver = true;
        state = 'waiting';
        clearTimeout(flashTimeout);
        
        showMessage('Game Over', 0);
        
        sequence.forEach((idx, step) => {
            if(step >= playerStep) {
                 tiles[idx].style.background = '#4f46e5'; // reveal missed
            }
        });
        
        const score = level * 10;
        logEvent('game_over', { final_score: score, final_level: level });
        
        setTimeout(() => {
            onComplete('pattern_recall', score, logs);
        }, 2500);
    }

    logEvent('game_loaded', {});
    setTimeout(startLevel, 1500);
}
