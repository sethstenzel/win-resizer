import win32gui
import win32con
import win32api
from screeninfo import get_monitors
from nicegui import ui, app


class WindowResizer:
    def __init__(self):
        self.target_window = None
        self.target_window_title = None
        self.monitors = []
        self.selected_monitor = None
        self.width_input = None
        self.height_input = None
        self.status_label = None
        self.target_label = None
        self.monitor_radio = None
        self.targeting_task = None

        self.refresh_monitors()

    def refresh_monitors(self):
        """Get all available monitors"""
        self.monitors = list(get_monitors())
        if self.monitors and not self.selected_monitor:
            self.selected_monitor = 0

    def get_monitor_info(self, monitor_index):
        """Get information about a specific monitor"""
        if 0 <= monitor_index < len(self.monitors):
            monitor = self.monitors[monitor_index]
            return {
                'x': monitor.x,
                'y': monitor.y,
                'width': monitor.width,
                'height': monitor.height
            }
        return None

    def enum_windows_callback(self, hwnd, results):
        """Callback for enumerating windows"""
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                results.append((hwnd, title))

    def get_window_under_cursor(self):
        """Get the window handle under the cursor"""
        x, y = win32api.GetCursorPos()
        hwnd = win32gui.WindowFromPoint((x, y))

        # Get the top-level window
        while win32gui.GetParent(hwnd) != 0:
            hwnd = win32gui.GetParent(hwnd)

        return hwnd

    def wait_for_mouse_click(self):
        """Wait for a mouse click and return True when clicked"""
        import ctypes
        # Check if left mouse button is pressed (high bit set means key is down)
        return ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000 != 0

    def start_target_mode(self):
        """Start window targeting mode"""
        import asyncio

        # Cancel any existing targeting task
        if self.targeting_task and not self.targeting_task.done():
            self.targeting_task.cancel()

        # Store reference to current window
        windows = []
        win32gui.EnumWindows(self.enum_windows_callback, windows)
        nicegui_hwnd = None
        for hwnd, title in windows:
            if "Window Resizer" in title:
                nicegui_hwnd = hwnd
                break

        async def do_targeting():
            try:
                self.status_label.text = "Click on the window you want to target..."

                # Wait for mouse click
                await asyncio.sleep(0.2)  # Small delay after button click

                # Poll for mouse click with timeout
                max_wait_time = 60  # 60 seconds timeout
                elapsed_time = 0
                while elapsed_time < max_wait_time:
                    if self.wait_for_mouse_click():
                        # Wait a bit for click to complete
                        await asyncio.sleep(0.1)
                        break
                    await asyncio.sleep(0.05)  # Check every 50ms
                    elapsed_time += 0.05
                else:
                    # Timeout reached
                    self.status_label.text = "Targeting timed out. Try again."
                    return

                # Get window under cursor
                target_hwnd = self.get_window_under_cursor()
                target_title = win32gui.GetWindowText(target_hwnd)

                # Update target info
                if target_hwnd and target_title and target_hwnd != nicegui_hwnd:
                    self.target_window = target_hwnd
                    self.target_window_title = target_title
                    self.target_label.text = f"Target: {target_title}"
                    self.status_label.text = "Window targeted successfully!"
                else:
                    self.status_label.text = "Failed to target window. Try again."
            except asyncio.CancelledError:
                # Task was cancelled
                self.status_label.text = "Targeting cancelled."
                raise

        self.targeting_task = asyncio.create_task(do_targeting())

    def resize_window(self):
        """Resize and center the target window on selected monitor"""
        if not self.target_window:
            self.status_label.text = "No target window selected!"
            return

        try:
            width = int(self.width_input.value)
            height = int(self.height_input.value)
        except ValueError:
            self.status_label.text = "Invalid width or height!"
            return

        monitor_info = self.get_monitor_info(self.selected_monitor)
        if not monitor_info:
            self.status_label.text = "Invalid monitor selected!"
            return

        # Validate size bounds
        if width < 100 or height < 100:
            self.status_label.text = "Width and height must be at least 100!"
            return

        if width > monitor_info['width'] or height > monitor_info['height']:
            self.status_label.text = f"Size exceeds monitor bounds ({monitor_info['width']}x{monitor_info['height']})!"
            return

        # Calculate centered position
        center_x = monitor_info['x'] + (monitor_info['width'] - width) // 2
        center_y = monitor_info['y'] + (monitor_info['height'] - height) // 2

        # Check if window still exists
        if not win32gui.IsWindow(self.target_window):
            self.status_label.text = "Target window no longer exists!"
            self.target_window = None
            self.target_window_title = None
            self.target_label.text = "Target: None"
            return

        # Restore window if minimized or maximized
        win32gui.ShowWindow(self.target_window, win32con.SW_RESTORE)

        # Move and resize the window
        win32gui.SetWindowPos(
            self.target_window,
            win32con.HWND_TOP,
            center_x,
            center_y,
            width,
            height,
            win32con.SWP_SHOWWINDOW
        )

        self.status_label.text = f"Window resized to {width}x{height} and centered on monitor {self.selected_monitor + 1}!"

    def update_monitor_selection(self, value):
        """Update selected monitor and adjust input bounds"""
        self.selected_monitor = value
        monitor_info = self.get_monitor_info(value)
        if monitor_info:
            self.width_input.props(f'max={monitor_info["width"]}')
            self.height_input.props(f'max={monitor_info["height"]}')
            self.status_label.text = f"Monitor {value + 1} selected ({monitor_info['width']}x{monitor_info['height']})"


def create_ui():
    """Create the NiceGUI interface"""
    resizer = WindowResizer()

    # Add shutdown handler to cancel any running tasks
    async def cleanup():
        if resizer.targeting_task and not resizer.targeting_task.done():
            resizer.targeting_task.cancel()
            try:
                await resizer.targeting_task
            except:
                pass

    app.on_shutdown(cleanup)

    ui.page_title("Window Resizer")

    with ui.card().classes('w-full max-w-md mx-auto mt-8 p-6'):
        ui.label('Window Resizer').classes('text-2xl font-bold mb-4')

        # Target window section
        with ui.card().classes('w-full mb-4 p-4'):
            ui.label('Target Window').classes('font-semibold mb-2')
            resizer.target_label = ui.label('Target: None').classes('text-sm text-gray-600 mb-2')
            ui.button('Target Window', on_click=resizer.start_target_mode).classes('w-full')

        # Monitor selection section
        with ui.card().classes('w-full mb-4 p-4'):
            ui.label('Select Monitor').classes('font-semibold mb-2')

            monitor_options = {}
            for i, monitor in enumerate(resizer.monitors):
                monitor_options[i] = f"Monitor {i + 1} ({monitor.width}x{monitor.height})"

            resizer.monitor_radio = ui.radio(
                monitor_options,
                value=0,
                on_change=lambda e: resizer.update_monitor_selection(e.value)
            ).classes('w-full')

        # Size input section
        with ui.card().classes('w-full mb-4 p-4'):
            ui.label('Window Size').classes('font-semibold mb-2')

            monitor_info = resizer.get_monitor_info(0)
            max_width = monitor_info['width'] if monitor_info else 1920
            max_height = monitor_info['height'] if monitor_info else 1080

            with ui.row().classes('w-full gap-2'):
                with ui.column().classes('flex-1'):
                    ui.label('Width').classes('text-sm')
                    resizer.width_input = ui.number(
                        label='Width',
                        value=800,
                        min=100,
                        max=max_width,
                        step=10
                    ).classes('w-full')

                with ui.column().classes('flex-1'):
                    ui.label('Height').classes('text-sm')
                    resizer.height_input = ui.number(
                        label='Height',
                        value=600,
                        min=100,
                        max=max_height,
                        step=10
                    ).classes('w-full')

        # Resize button
        ui.button('Resize & Center', on_click=resizer.resize_window).classes('w-full mb-4')

        # Status label
        resizer.status_label = ui.label('Ready').classes('text-sm text-center text-gray-600')


def main():
    create_ui()
    ui.run(
        title='Window Resizer',
        native=True,
        window_size=(525, 900),
        reload=False,
        show=True,
        port=0  # Use random available port
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
