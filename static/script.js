// Configuration
const API_BASE = window.location.origin;
let pathData = [];
let canvas, ctx;
let gridSize = 20;
let robotPos = { x: 10, y: 10 };
let robotDir = 0; // 0=up, 1=right, 2=down, 3=left

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    canvas = document.getElementById('pathCanvas');
    ctx = canvas.getContext('2d');
    initCanvas();
    checkStatus();
    loadSavedPaths();
    setInterval(checkStatus, 5000);
});

// Status Check
async function checkStatus() {
    try {
        const response = await fetch(`${API_BASE}/api/status`);
        const data = await response.json();
        const statusEl = document.getElementById('status');
        if (data.status === 'success') {
            statusEl.textContent = '🟢 Connected';
            statusEl.className = 'status connected';
        }
    } catch (error) {
        const statusEl = document.getElementById('status');
        statusEl.textContent = '🔴 Disconnected';
        statusEl.className = 'status error';
    }
}

// Notification
function showNotification(message, isError = false) {
    const notification = document.getElementById('notification');
    notification.textContent = message;
    notification.className = 'notification show' + (isError ? ' error' : '');
    setTimeout(() => {
        notification.className = 'notification';
    }, 3000);
}

// Camera Functions
function startCamera() {
    fetch(`${API_BASE}/api/camera/start`, { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            document.getElementById('cameraFeed').src = `${API_BASE}/video_feed`;
            document.getElementById('cameraFeed').style.display = 'block';
            document.getElementById('cameraPlaceholder').style.display = 'none';
            showNotification('Camera started');
        })
        .catch(error => showNotification('Failed to start camera', true));
}

function stopCamera() {
    fetch(`${API_BASE}/api/camera/stop`, { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            document.getElementById('cameraFeed').style.display = 'none';
            document.getElementById('cameraPlaceholder').style.display = 'block';
            document.getElementById('cameraFeed').src = '';
            showNotification('Camera stopped');
        })
        .catch(error => showNotification('Failed to stop camera', true));
}

// Direction Control
async function moveDirection(direction) {
    const duration = parseFloat(document.getElementById('moveDuration').value);
    try {
        const response = await fetch(`${API_BASE}/api/direction`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ direction, duration })
        });
        const data = await response.json();
        showNotification(data.message);
    } catch (error) {
        showNotification('Failed to move', true);
    }
}

// Motor Testing
async function testMotor(motorNum, direction) {
    const duration = 1.0;
    try {
        const response = await fetch(`${API_BASE}/api/motor/test`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ motor: motorNum, direction, duration })
        });
        const data = await response.json();
        showNotification(data.message);
    } catch (error) {
        showNotification('Failed to test motor', true);
    }
}

// Servo Control - REAL-TIME
function updateServoDisplay(servoName, value) {
    document.getElementById(`${servoName}Value`).textContent = value;
    // Send to server immediately for real-time control
    setServoRealtime(servoName, value);
}

async function setServoRealtime(servoName, angle) {
    try {
        await fetch(`${API_BASE}/api/servo/set`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ servo: servoName, angle: parseInt(angle) })
        });
    } catch (error) {
        console.error('Servo control error:', error);
    }
}

async function setServo(servoName) {
    const sliderMap = {
        'gripper': 'servoGripper',
        'joint1': 'servoJoint1',
        'joint2': 'servoJoint2'
    };
    const angle = parseInt(document.getElementById(sliderMap[servoName]).value);
    try {
        const response = await fetch(`${API_BASE}/api/servo/set`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ servo: servoName, angle })
        });
        const data = await response.json();
        showNotification(`${servoName} set to ${angle}°`);
    } catch (error) {
        showNotification('Failed to set servo', true);
    }
}

async function testServo(servoName) {
    try {
        const response = await fetch(`${API_BASE}/api/servo/test`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ servo: servoName })
        });
        const data = await response.json();
        showNotification(data.message);
    } catch (error) {
        showNotification('Failed to test servo', true);
    }
}

async function servoPreset(preset) {
    const presets = {
        home: { gripper: 90, joint1: 90, joint2: 90 },
        pickup: { gripper: 68, joint1: 45, joint2: 113 },
        drop: { gripper: 12, joint1: 171, joint2: 27 }
    };
    
    if (presets[preset]) {
        for (const [servo, angle] of Object.entries(presets[preset])) {
            await setServoAngle(servo, angle);
            await new Promise(resolve => setTimeout(resolve, 500));
        }
        showNotification(`Moved to ${preset} position`);
    }
}

async function setServoAngle(servoName, angle) {
    await fetch(`${API_BASE}/api/servo/set`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ servo: servoName, angle })
    });
}

// Path Creator - Canvas
function initCanvas() {
    drawGrid();
    drawRobot();
}

function drawGrid() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#ddd';
    ctx.lineWidth = 1;
    
    for (let i = 0; i <= canvas.width; i += gridSize) {
        ctx.beginPath();
        ctx.moveTo(i, 0);
        ctx.lineTo(i, canvas.height);
        ctx.stroke();
    }
    
    for (let i = 0; i <= canvas.height; i += gridSize) {
        ctx.beginPath();
        ctx.moveTo(0, i);
        ctx.lineTo(canvas.width, i);
        ctx.stroke();
    }
}

function drawRobot() {
    const x = robotPos.x * gridSize;
    const y = robotPos.y * gridSize;
    
    // Draw trail
    ctx.fillStyle = 'rgba(102, 126, 234, 0.3)';
    ctx.fillRect(x, y, gridSize, gridSize);
    
    // Draw robot
    ctx.fillStyle = '#667eea';
    ctx.beginPath();
    ctx.arc(x + gridSize/2, y + gridSize/2, gridSize/3, 0, Math.PI * 2);
    ctx.fill();
    
    // Draw direction indicator
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 2;
    ctx.beginPath();
    const centerX = x + gridSize/2;
    const centerY = y + gridSize/2;
    const dirMap = [
        [0, -gridSize/3],  // up
        [gridSize/3, 0],   // right
        [0, gridSize/3],   // down
        [-gridSize/3, 0]   // left
    ];
    ctx.moveTo(centerX, centerY);
    ctx.lineTo(centerX + dirMap[robotDir][0], centerY + dirMap[robotDir][1]);
    ctx.stroke();
}

function addPathStep(action) {
    const duration = parseFloat(document.getElementById('stepDuration').value);
    
    pathData.push({ action, duration });
    
    // Update robot position on canvas
    const oldX = robotPos.x;
    const oldY = robotPos.y;
    
    if (action === 'forward') {
        if (robotDir === 0) robotPos.y = Math.max(0, robotPos.y - 1);
        else if (robotDir === 1) robotPos.x = Math.min(19, robotPos.x + 1);
        else if (robotDir === 2) robotPos.y = Math.min(19, robotPos.y + 1);
        else if (robotDir === 3) robotPos.x = Math.max(0, robotPos.x - 1);
    } else if (action === 'backward') {
        if (robotDir === 0) robotPos.y = Math.min(19, robotPos.y + 1);
        else if (robotDir === 1) robotPos.x = Math.max(0, robotPos.x - 1);
        else if (robotDir === 2) robotPos.y = Math.max(0, robotPos.y - 1);
        else if (robotDir === 3) robotPos.x = Math.min(19, robotPos.x + 1);
    } else if (action === 'pivot_left') {
        robotDir = (robotDir + 3) % 4;
    } else if (action === 'pivot_right') {
        robotDir = (robotDir + 1) % 4;
    }
    
    drawGrid();
    drawRobot();
    updatePathSteps();
}

function clearLastStep() {
    if (pathData.length > 0) {
        pathData.pop();
        resetRobotPath();
        updatePathSteps();
    }
}

function clearPath() {
    pathData = [];
    robotPos = { x: 10, y: 10 };
    robotDir = 0;
    drawGrid();
    drawRobot();
    updatePathSteps();
    showNotification('Path cleared');
}

function resetRobotPath() {
    robotPos = { x: 10, y: 10 };
    robotDir = 0;
    drawGrid();
    
    for (const step of pathData) {
        if (step.action === 'forward') {
            if (robotDir === 0) robotPos.y = Math.max(0, robotPos.y - 1);
            else if (robotDir === 1) robotPos.x = Math.min(19, robotPos.x + 1);
            else if (robotDir === 2) robotPos.y = Math.min(19, robotPos.y + 1);
            else if (robotDir === 3) robotPos.x = Math.max(0, robotPos.x - 1);
        } else if (step.action === 'backward') {
            if (robotDir === 0) robotPos.y = Math.min(19, robotPos.y + 1);
            else if (robotDir === 1) robotPos.x = Math.max(0, robotPos.x - 1);
            else if (robotDir === 2) robotPos.y = Math.max(0, robotPos.y - 1);
            else if (robotDir === 3) robotPos.x = Math.min(19, robotPos.x + 1);
        } else if (step.action === 'pivot_left') {
            robotDir = (robotDir + 3) % 4;
        } else if (step.action === 'pivot_right') {
            robotDir = (robotDir + 1) % 4;
        }
    }
    
    drawRobot();
}

function updatePathSteps() {
    const container = document.getElementById('pathSteps');
    container.innerHTML = '';
    
    pathData.forEach((step, index) => {
        const div = document.createElement('div');
        div.className = 'path-step';
        div.innerHTML = `
            <span>${index + 1}. ${step.action} (${step.duration}s)</span>
        `;
        container.appendChild(div);
    });
}

// Save Path
async function savePath() {
    const label = document.getElementById('pathLabel').value.trim();
    
    if (!label) {
        showNotification('Please enter a path name', true);
        return;
    }
    
    if (pathData.length === 0) {
        showNotification('Path is empty', true);
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/api/path/save`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ label, path: pathData })
        });
        const data = await response.json();
        
        if (data.status === 'success') {
            showNotification(`Path saved as ${data.label}`);
            
            // Show QR code
            document.getElementById('qrImage').src = 'data:image/png;base64,' + data.qr_code;
            document.getElementById('qrLabel').textContent = `Label: ${data.label}`;
            document.getElementById('qrSection').style.display = 'block';
            
            loadSavedPaths();
        }
    } catch (error) {
        showNotification('Failed to save path', true);
    }
}

// Download QR
function downloadQR() {
    const img = document.getElementById('qrImage');
    const label = document.getElementById('qrLabel').textContent.replace('Label: ', '');
    
    const link = document.createElement('a');
    link.download = `qr_${label}.png`;
    link.href = img.src;
    link.click();
}

// Load Saved Paths
async function loadSavedPaths() {
    try {
        const response = await fetch(`${API_BASE}/api/path/list`);
        const data = await response.json();
        
        const container = document.getElementById('savedPaths');
        container.innerHTML = '';
        
        if (data.paths.length === 0) {
            container.innerHTML = '<p>No saved paths</p>';
            return;
        }
        
        data.paths.forEach(path => {
            const div = document.createElement('div');
            div.className = 'saved-path-item';
            div.textContent = path;
            div.onclick = () => loadPath(path);
            container.appendChild(div);
        });
    } catch (error) {
        document.getElementById('savedPaths').innerHTML = '<p>Failed to load paths</p>';
    }
}

async function loadPath(label) {
    try {
        const response = await fetch(`${API_BASE}/api/path/load`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ label })
        });
        const data = await response.json();
        
        if (data.status === 'success') {
            pathData = data.path;
            document.getElementById('pathLabel').value = data.label;
            resetRobotPath();
            updatePathSteps();
            showNotification(`Loaded path: ${data.label}`);
        }
    } catch (error) {
        showNotification('Failed to load path', true);
    }
}

function loadPathDialog() {
    const paths = document.querySelectorAll('.saved-path-item');
    if (paths.length === 0) {
        showNotification('No saved paths available', true);
    } else {
        showNotification('Click on a saved path below to load it');
    }
}

// Keyboard controls
document.addEventListener('keydown', function(e) {
    if (e.target.tagName === 'INPUT') return;
    
    switch(e.key) {
        case 'w':
        case 'ArrowUp':
            moveDirection('forward');
            break;
        case 's':
        case 'ArrowDown':
            moveDirection('backward');
            break;
        case 'a':
        case 'ArrowLeft':
            moveDirection('left');
            break;
        case 'd':
        case 'ArrowRight':
            moveDirection('right');
            break;
        case ' ':
            moveDirection('stop');
            e.preventDefault();
            break;
    }
});
