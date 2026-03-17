import styles from './index.module.css'
import { FC, JSX } from 'react'
import { Link, useLocation } from 'react-router-dom'

export interface IMenuProps {
  id: string
  name: string
  icon: JSX.Element
  path: string
}

interface IMenuItem {
  menuItem: IMenuProps
}

const MenuBar: ({ menuItem }: { menuItem: any }) => JSX.Element = ({ menuItem }) => {
  const location = useLocation()
  const isActive =
    location.pathname.startsWith(menuItem.path + '/') || location.pathname === menuItem.path

  return (
    <Link to={menuItem.path} className="w-full md:w-full flex-shrink-0">
      <div
        className={
          styles.menuBar +
          ' flex h-12 w-full md:w-full min-w-max md:min-w-0 items-center gap-2 md:gap-1 rounded px-3 md:px-2 mobile-touch' +
          (isActive ? ' bg-[#F0F0F0] font-semibold text-blue-600' : '')
        }
      >
        <div className="h-5 w-5 md:h-6 md:w-6 flex-shrink-0">{menuItem.icon}</div>
        <div className="text-sm md:text-[16px] whitespace-nowrap md:whitespace-normal">{menuItem.name}</div>
      </div>
    </Link>
  )
}

export default MenuBar
