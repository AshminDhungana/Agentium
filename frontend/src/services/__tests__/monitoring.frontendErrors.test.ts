import { monitoringService } from '../monitoring';
import { api } from '../api';

// Mock the api module
vi.mock('../api', () => ({
  api: {
    get: vi.fn(),
  },
}));

describe('monitoringService.getFrontendErrors', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('calls correct endpoint with params and returns typed response', async () => {
    const mockResponse = {
      data: {
        errors: [
          {
            id: 'uuid-1',
            created_at: '2026-12-08T10:30:00Z',
            message: 'Test error',
            name: 'TypeError',
            stack: 'TypeError: Test error\n    at Component',
            component_stack: 'in Component',
            url: 'https://app.example.com/page',
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
        filters: { days: 7, error_name: null, url_contains: null },
      },
    };
    (api.get as vi.Mock).mockResolvedValue(mockResponse);

    const result = await monitoringService.getFrontendErrors({
      days: 7,
      limit: 50,
      offset: 0,
      error_name: 'TypeError',
      url_contains: 'dashboard',
    });

    expect(api.get).toHaveBeenCalledWith(
      '/api/v1/monitoring/frontend/errors?days=7&limit=50&offset=0&error_name=TypeError&url_contains=dashboard'
    );
    expect(result.errors).toHaveLength(1);
    expect(result.errors[0].name).toBe('TypeError');
    expect(result.total).toBe(1);
  });

  it('omits undefined params from query string', async () => {
    const mockResponse = { data: { errors: [], total: 0, limit: 50, offset: 0, filters: { days: 7, error_name: null, url_contains: null } } };
    (api.get as vi.Mock).mockResolvedValue(mockResponse);

    await monitoringService.getFrontendErrors({ days: 30 });

    expect(api.get).toHaveBeenCalledWith('/api/v1/monitoring/frontend/errors?days=30');
  });
});