import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { avatarSrc, initials } from './avatars'
import { UserAvatar } from './UserAvatar'

describe('avatars', () => {
  it('prefers the uploaded picture, then the default one', () => {
    expect(
      avatarSrc({
        avatar_url: '/api/v1/avatars/t',
        default_avatar: 'avatar_02',
      }),
    ).toBe('/api/v1/avatars/t')
    expect(avatarSrc({ avatar_url: null, default_avatar: 'avatar_02' })).toBe(
      '/avatars/avatar_02.svg',
    )
    expect(avatarSrc({ avatar_url: null, default_avatar: null })).toBeNull()
  })

  it('falls back to the first letter of the name', () => {
    expect(initials(' demo ')).toBe('D')
    expect(initials('')).toBe('?')
    render(
      <UserAvatar
        user={{ avatar_url: null, default_avatar: null, display_name: 'zed' }}
      />,
    )
    expect(screen.getByText('Z')).toBeInTheDocument()
  })

  it('shows the picture', () => {
    const { container } = render(
      <UserAvatar
        user={{
          avatar_url: null,
          default_avatar: 'avatar_01',
          display_name: 'A',
        }}
      />,
    )
    expect(container.querySelector('img')).toHaveAttribute(
      'src',
      '/avatars/avatar_01.svg',
    )
  })
})
